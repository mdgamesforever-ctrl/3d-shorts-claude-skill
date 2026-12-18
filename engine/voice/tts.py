#!/usr/bin/env python3
"""Script -> voice.wav + lines.json (real per-line timings, no speech recognition needed).

  python engine/voice/tts.py projects/<slug>/script.txt out/<slug>/voice [--engine piper|gemini|elevenlabs]
                             [--speaker N] [--speed 1.0] [--audition]

script.txt: one narration line per text line (a line = one caption group = usually one shot beat).  Blank lines and lines
starting with # are ignored.
Engines
  piper       (default) free, local, offline.  Voice = assets/voices/en_US-libritts_r-medium.onnx (CC BY 4.0), 904 speakers.
  gemini      needs GEMINI_API_KEY (Google AI Studio key).  Model: env GEMINI_TTS_MODEL (default gemini-2.5-flash-preview-tts),
              voice: Charon (the Unsealed Lab voice for every video; --gemini-voice / shots.json "voice": {"name"} overrides).  The WHOLE script is recorded in ONE request (free keys allow only a
              few requests a day, and one take keeps the delivery continuous); the take is then split into the script lines
              at its pauses (see split_take) and cached, so re-runs and re-splits never call the API again.
              Delivery notes: <project>/voice_style.txt if present, else env GEMINI_TTS_STYLE, else a neutral default.
  elevenlabs  needs ELEVENLABS_API_KEY and ELEVENLABS_VOICE_ID.
--audition writes a short sample for speakers 0..11 so you can pick a Piper voice (then pass --speaker N).
Per-line takes are cached by content hash in <out>/takes/, so re-running after a script edit only synthesises changed lines
(gemini: the one whole-script take is cached by script + style + model + voice; any script edit needs a new request).
"""
import argparse, base64, hashlib, json, os, subprocess, sys, time, urllib.request, urllib.error, wave
import numpy as np

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
RATE = 24000
LEAD, GAP, TAIL = 0.45, 0.28, 0.9     # silence before the first line, between lines, after the last (seconds)
PIPER_MODEL = os.path.join(ROOT, "assets", "voices", "en_US-libritts_r-medium.onnx")
DEFAULT_SPEAKER = 0


def read_lines(path):
    return read_script(path)[0]


GROUP_NOTES = {}                      # first line index of a voice group -> extra delivery note ("# voice-group: <note>")


def read_script(path):
    """-> (lines, group_starts, chapters).  "# voice-group: <note>" also stores <note> in GROUP_NOTES (sent with that
    group's request only, e.g. "read the line about the deaths more slowly").  A "# voice-group" comment row starts a new Gemini request at the next line
    (long scripts: free keys allow ~10 requests a day, and one very long take drifts); "# [CH3 THE JOINT]" rows mark
    chapters -> [(first line index, "CH3", "THE JOINT")].  Without markers there is one group starting at line 0."""
    import re
    out, groups, chapters = [], [], []
    for ln in open(path, encoding="utf-8").read().splitlines():
        ln = ln.strip()
        if ln.lower().startswith("# voice-group"):
            groups.append(len(out))
            note = ln[len("# voice-group"):].lstrip(" :").strip()
            if note:
                GROUP_NOTES[len(out)] = note
            continue
        m = re.match(r"#\s*\[(CH\w*)\s+([^\]]+)\]", ln)
        if m:
            chapters.append((len(out), m.group(1), m.group(2).strip()))
            continue
        if ln and not ln.startswith("#"):
            out.append(ln)
    groups = sorted(set([0] + [g for g in groups if g < len(out)]))
    return out, groups, chapters


def read_wav(path):
    with wave.open(path, "rb") as w:
        sr, ch, sw = w.getframerate(), w.getnchannels(), w.getsampwidth()
        a = np.frombuffer(w.readframes(w.getnframes()), dtype={1: np.uint8, 2: np.int16, 4: np.int32}[sw]).astype(np.float32)
    if sw == 2:
        a /= 32768.0
    if ch > 1:
        a = a.reshape(-1, ch).mean(1)
    return a, sr


def resample(a, sr):
    if sr == RATE:
        return a
    from scipy.signal import resample_poly
    g = int(np.gcd(sr, RATE))
    return resample_poly(a, RATE // g, sr // g).astype(np.float32)


def write_wav(path, a):
    a = np.clip(a, -1, 1)
    with wave.open(path, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(RATE)
        w.writeframes((a * 32767).astype(np.int16).tobytes())


def strip_stream_junk(a, frame=0.01, quiet_db=-50.0, min_quiet=0.12, max_junk=0.5):
    """Drop a short burst of non-speech at the very end of a take (some TTS streams end with ~0.2 s of loud DC-offset
    garbage after the last word's silence).  A tail is junk when it follows >= min_quiet s of near silence, lasts
    < max_junk s and is mostly DC (|frame mean| / frame RMS > 0.25 - speech is centred on zero)."""
    n = int(frame * RATE)
    m = len(a) // n
    if m < 10:
        return a, 0.0
    fr = a[: m * n].reshape(m, n)
    rms = np.sqrt((fr ** 2).mean(1)) + 1e-9
    db = 20 * np.log10(rms)
    i, run = m - 1, 0
    while i >= 0 and i > m - 1 - int((max_junk + min_quiet) / frame):
        run = run + 1 if db[i] < quiet_db else 0
        if run >= int(min_quiet / frame):
            break
        i -= 1
    else:
        return a, 0.0
    j = i + run                                       # first frame after the quiet run
    tail = fr[j:]
    if len(tail) == 0 or len(tail) * frame >= max_junk:
        return a, 0.0
    loud = tail[np.sqrt((tail ** 2).mean(1)) > 10 ** (quiet_db / 20)]
    if len(loud) == 0:
        return a, 0.0
    dc = float(np.mean(np.abs(loud.mean(1)) / (np.sqrt((loud ** 2).mean(1)) + 1e-9)))
    if dc < 0.25:
        return a, 0.0
    cut = (i + 2) * n                                 # keep a little of the silence before the junk
    return a[:cut], round((len(a) - cut) / RATE, 3)


def trim_silence(a, thresh=0.004, keep=0.06):
    idx = np.where(np.abs(a) > thresh)[0]
    if len(idx) == 0:
        return a
    k = int(keep * RATE)
    return a[max(0, idx[0] - k): idx[-1] + k]


def tighten(a, max_pause=0.12, frame=0.01, rel_db=-34.0, keep=0.04):
    """Shorten every silent run inside the clip to max_pause and cut tail noise (crackle/clicks after the last word):
    the clip ends `keep` s after the last 10 ms frame within rel_db of the loud speech."""
    hop = int(frame * RATE)
    n = len(a) // hop
    if n < 3:
        return a
    db = 20 * np.log10(np.sqrt(np.mean(a[:n * hop].reshape(n, hop) ** 2, axis=1) + 1e-12))
    voiced = db > np.percentile(db, 97) + rel_db
    idx = np.where(voiced)[0]
    if len(idx) == 0:
        return a
    out, i, lim = [], idx[0], int(max_pause / frame)
    out.append(a[max(0, (idx[0] - 2) * hop): idx[0] * hop])
    while i <= idx[-1]:
        j = i
        while j <= idx[-1] and voiced[j] == voiced[i]:
            j += 1
        seg = a[i * hop: j * hop]
        if not voiced[i] and (j - i) > lim:
            h = lim * hop // 2
            seg = np.concatenate([seg[:h], seg[-h:]])
        out.append(seg)
        i = j
    out.append(a[(idx[-1] + 1) * hop: min(len(a), (idx[-1] + 1) * hop + int(keep * RATE))])
    return np.concatenate(out)


def atempo(a, factor, tmp):
    """Pitch-preserving speed-up via ffmpeg atempo (factor > 1 = faster)."""
    write_wav(tmp + ".in.wav", a)
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", tmp + ".in.wav", "-af", f"atempo={factor:.4f}", "-ar", str(RATE), tmp + ".out.wav"], check=True)
    b, _ = read_wav(tmp + ".out.wav")
    for f in (tmp + ".in.wav", tmp + ".out.wav"):
        os.remove(f)
    return b


def fade_tail(a, sec=0.3):
    n = min(len(a), int(sec * RATE))
    a = a.copy()
    a[-n:] *= np.linspace(1.0, 0.0, n) ** 1.5
    return a


# ---------------------------------------------------------------- engines
def synth_piper(text, out_wav, speaker, speed):
    if not os.path.exists(PIPER_MODEL):
        sys.exit("Piper voice missing: %s\nRun engine/setup/install.sh (or: python -m piper.download_voices en_US-libritts_r-medium "
                 "--download-dir assets/voices)" % PIPER_MODEL)
    cmd = [sys.executable, "-m", "piper", "-m", PIPER_MODEL, "-f", out_wav, "-s", str(speaker),
           "--length-scale", str(1.0 / speed), "--sentence-silence", "0.12"]
    r = subprocess.run(cmd, input=text.encode("utf-8"), capture_output=True)
    if r.returncode != 0 or not os.path.exists(out_wav):
        sys.exit("piper failed:\n" + r.stderr.decode("utf-8", "replace")[-800:])


def _http_json(url, payload, headers, timeout=120):
    req = urllib.request.Request(url, json.dumps(payload).encode(), {"Content-Type": "application/json", **headers})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.loads(r.read())
    except urllib.error.HTTPError as e:
        body = e.read().decode('utf-8', 'replace')
        if e.code == 429:                              # name the quota that ran out (per minute or per day) and when to retry
            import re as _re
            ids = sorted(set(_re.findall(r'"quotaId":\s*"([^"]+)"', body)))
            delay = _re.findall(r'"retryDelay":\s*"([^"]+)"', body)
            sys.exit(f"HTTP 429 from {url.split('?')[0]}: quota {', '.join(ids) or '?'}; retry after {delay[0] if delay else '?'}")
        sys.exit(f"HTTP {e.code} from {url.split('?')[0]}: {body[:400]}")


DEFAULT_STYLE = "Clear, friendly explainer voice. Natural pace, a short beat between lines."
GAP_MAX, GAP_MIN = 0.40, 0.10
REQUEST_GAP = 30.0                  # seconds between two Gemini requests (at least 25 s)       # gemini: pauses between lines are kept as spoken, but capped (no dead air)


KIND = "short vertical explainer video"
VOICE = "Charon"                      # Unsealed Lab voice for ALL videos, Shorts and long (CLAUDE.md)


def load_say(script_path):
    """<project>/say.json {"AZ-5": "A Z Five"}: caption text -> what the voice says.  Captions keep the script text;
    only the text sent to the voice engine (and matched against the take) is replaced."""
    p = os.path.join(os.path.dirname(os.path.abspath(script_path)), "say.json")
    return json.load(open(p, encoding="utf-8")) if os.path.exists(p) else {}


def spoken(text, say):
    for k, v in say.items():
        text = text.replace(k, v)
    return text


def gemini_prompt(lines, style):
    """One prompt for the whole script (or one voice group): director's notes + the transcript, one script line per line."""
    return ("# DIRECTOR'S NOTES\n"
            f"Voice-over for a {KIND}. Performance: {style.strip()}\n"
            "Read the transcript exactly as written, word for word, and nothing else: do not read these notes or any heading. "
            "Each transcript line is one beat: leave a short, clear breath between lines, never a long pause.\n\n"
            "# TRANSCRIPT\n" + "\n".join(lines))


def synth_gemini(text, out_wav):
    """One generateContent call -> out_wav (mono 16-bit PCM at the rate the API reports).  Never retries on its own:
    every call counts against the daily request limit.  The key travels only in the x-goog-api-key header."""
    key = os.environ.get("GEMINI_API_KEY")
    if not key:
        sys.exit("GEMINI_API_KEY is not set (get a key at https://aistudio.google.com/apikey) - or use --engine piper")
    model = os.environ.get("GEMINI_TTS_MODEL", "gemini-2.5-flash-preview-tts")
    voice = VOICE
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
    print(f"gemini: 1 request ({model}, voice {voice}, {len(text)} chars)", flush=True)
    d = _http_json(url, {"contents": [{"parts": [{"text": text}]}],
                         "generationConfig": {"responseModalities": ["AUDIO"],
                                              "speechConfig": {"voiceConfig": {"prebuiltVoiceConfig": {"voiceName": voice}}}}},
                   {"x-goog-api-key": key}, timeout=600)
    try:
        parts = d["candidates"][0]["content"]["parts"]
    except (KeyError, IndexError):
        sys.exit("gemini: no audio in the response: " + json.dumps(d)[:400])
    pcm, rate = b"", 24000
    for p in parts:
        inl = p.get("inlineData") or {}
        if inl.get("data"):
            pcm += base64.b64decode(inl["data"])                      # 16-bit mono PCM (audio/L16;codec=pcm;rate=24000)
            for tok in inl.get("mimeType", "").split(";"):
                if tok.strip().startswith("rate="):
                    rate = int(tok.strip()[5:])
    if len(pcm) < rate:                                               # under half a second of audio
        sys.exit("gemini: the response held almost no audio (finishReason %s)" % d["candidates"][0].get("finishReason"))
    with wave.open(out_wav + ".part", "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(rate); w.writeframes(pcm)
    os.replace(out_wav + ".part", out_wav)


def _weights(text):
    """Rough spoken length of a line: letters + digits (x3) + a little for every punctuation pause."""
    t = text.lower()
    return (sum(c.isalpha() for c in t) + 3 * sum(c.isdigit() for c in t)
            + 4 * sum(t.count(c) for c in ",;:") + 7 * sum(t.count(c) for c in ".!?") + 6)


def _asr_model():
    from faster_whisper import WhisperModel
    return WhisperModel(os.environ.get("SHORTS_ASR_MODEL", "small.en"), device="cpu", compute_type="int8")


def _asr_words(model, a, t0=0.0, beam=1):
    from math import gcd
    from scipy.signal import resample_poly
    g_ = gcd(16000, RATE)
    segs, _ = model.transcribe(resample_poly(a, 16000 // g_, RATE // g_).astype(np.float32), word_timestamps=True,
                               beam_size=beam, vad_filter=False)
    return [[round(w.start + t0, 3), round(w.end + t0, 3), w.word.strip()] for sg in segs for w in sg.words]


def _align(words, lines):
    """-> [(start, end, coverage)] per line: script tokens matched to transcript tokens in order (difflib)."""
    import difflib, re

    nums = {w: str(i) for i, w in enumerate("zero one two three four five six seven eight nine ten eleven twelve "
                                            "thirteen fourteen fifteen sixteen seventeen eighteen nineteen twenty".split())}

    def norm(t):
        t = re.sub(r"(\d),(\d)", r"\1\2", t.lower()).replace("-", " ")
        toks = [nums.get(w, w) for w in re.findall(r"[a-z']+|\d+", t)]
        out, run = [], []                          # spelled letters "a z" -> "az" (Whisper writes "AZ5" for "A Z Five")
        for w in toks + [""]:
            if len(w) == 1 and w.isalpha():
                run.append(w)
                continue
            out += ["".join(run)] if len(run) > 1 else run
            run = []
            if w:
                out.append(w)
        return out
    aw, ai = [], []
    for i, (_, _, w) in enumerate(words):
        for tok in norm(w):
            aw.append(tok); ai.append(i)
    sw, sl = [], []
    for k, ln in enumerate(lines):
        for tok in norm(ln):
            sw.append(tok); sl.append(k)
    sm = difflib.SequenceMatcher(None, sw, aw, autojunk=False)
    mp = {}
    for x, y, n in sm.get_matching_blocks():
        for j in range(n):
            mp[x + j] = y + j
    out = []
    for k in range(len(lines)):
        tot = [j for j in range(len(sw)) if sl[j] == k]
        ks = [j for j in tot if j in mp]
        out.append((words[ai[mp[ks[0]]]][0], words[ai[mp[ks[-1]]]][1], len(ks) / max(1, len(tot))) if ks else None)
    return out


def asr_line_times(take_path, a, lines):
    """Word-level transcript of the take (faster-whisper, optional) aligned to the script lines -> [(start, end)] per line
    in take seconds, or None when faster-whisper is not installed.  Cached next to the take (<take>.asr.json), so it runs
    once per take.  A line the fast pass missed (Whisper sometimes skips a stretch: coverage under 60 % or under 0.3 s)
    is transcribed again on its own window with a wider beam and merged in.  split_take uses the result to cut every line
    at its own words."""
    cache = take_path + ".asr.json"
    model = None
    if os.path.exists(cache) and os.path.getmtime(cache) < os.path.getmtime(take_path):
        os.remove(cache)                           # a re-recorded take with the same prompt (same name): stale words
    if os.path.exists(cache):
        words = json.load(open(cache))
    else:
        try:
            model = _asr_model()
        except ImportError:
            return None
        print("split: transcribing the take to align the cuts (faster-whisper small.en, once per take)", flush=True)
        words = _asr_words(model, a)
        json.dump(words, open(cache, "w"))
    al = _align(words, lines)
    bad = [k for k, h in enumerate(al) if h is None or h[2] < 0.6 or h[1] - h[0] < 0.3]
    if bad:
        try:
            model = model or _asr_model()
        except ImportError:
            bad = []
        for k in bad:
            lo = next((al[j][1] for j in range(k - 1, -1, -1) if al[j] and j not in bad), 0.0)
            hi = next((al[j][0] for j in range(k + 1, len(al)) if al[j] and j not in bad), len(a) / RATE)
            lo, hi = max(0.0, lo - 0.2), min(len(a) / RATE, hi + 0.2)
            more = _asr_words(model, a[int(lo * RATE): int(hi * RATE)], t0=lo, beam=5)
            print(f"split: line {k} re-transcribed on {lo:.2f}-{hi:.2f} s: {' '.join(w[2] for w in more)[:80]}", flush=True)
            words = [w for w in words if not (lo + 0.05 < w[0] < hi - 0.05)] + more
            words.sort(key=lambda w: w[0])
        json.dump(words, open(cache, "w"))
        al = _align(words, lines)
    return [(h[0], h[1]) if h else None for h in al]


def split_take(a, lines, frame=0.01, min_gap=0.07, hints=None):
    """Split one continuous take into len(lines) segments at pauses.

    1. 10 ms frames are voiced when their level is within 38 dB of the loud speech (and above the noise floor).
    2. Every silent run >= min_gap is a candidate cut.
    3. A segmental dynamic programme picks len(lines)-1 cuts in order, so that each segment's length matches the
       share of the speaking time its text predicts (letters + punctuation), preferring longer pauses.  Pauses inside a
       line (after "pump." in "no pump. So what...") lose against the line ends because the segment lengths would no
       longer match the text.
    Returns [(start_s, end_s)] of speech per line and a small report."""
    hop = int(frame * RATE)
    n = len(a) // hop
    rms = np.sqrt(np.mean(a[:n * hop].reshape(n, hop) ** 2, axis=1) + 1e-12)
    db = 20 * np.log10(rms)
    thr = max(np.percentile(db, 8) + 8, np.percentile(db, 97) - 38)
    voiced = db > thr
    idx = np.where(voiced)[0]
    if len(idx) == 0:
        sys.exit("split: the take is silent")
    s0, s1 = idx[0], idx[-1] + 1
    gaps, i = [], s0
    while i < s1:
        if not voiced[i]:
            j = i
            while j < s1 and not voiced[j]:
                j += 1
            if (j - i) * frame >= min_gap:
                gaps.append((i, j))
            i = j
        else:
            i += 1
    N = len(lines)
    if N == 1:                                                 # one line: the whole speech span, nothing to split
        return [(s0 * frame, s1 * frame)], {"pauses_found": len(gaps), "cut_pauses_s": [], "longest_unused_pause_s":
                round(max([(e - b) * frame for b, e in gaps] or [0]), 2), "rate_ratio": [1.0]}
    if len(gaps) < N - 1:
        sys.exit(f"split: found only {len(gaps)} pauses for {N} lines - the take runs lines together; "
                 "re-split is impossible without a new request (ask the user before spending one)")
    if hints and all(h is not None for h in hints) and len(hints) == N:
        # transcript-guided: every line is cut at its own words.  Its edges snap to the first / last frame of firm speech
        # (within 30 dB of the loud speech: breaths between lines stay out of the clips) near the transcript's word times.
        firm = db > max(thr, np.percentile(db, 97) - 30)
        segs = []
        for k in range(N):
            lo = max(0, int((hints[k][0] - 0.30) / frame))
            hi = min(n, int((hints[k][1] + 0.40) / frame))
            if k > 0:
                lo = max(lo, int(segs[-1][1] / frame) + 1)
            if k < N - 1:
                hi = min(hi, int(hints[k + 1][0] / frame) - 2)
            fi = np.where(firm[lo:hi])[0]
            b_, e_ = (lo + fi[0], lo + fi[-1] + 1) if len(fi) else (int(hints[k][0] / frame), int(hints[k][1] / frame))
            segs.append((b_ * frame, e_ * frame))
        w = np.array([_weights(t) for t in lines], float)
        exp = w * (sum(e - b for b, e in segs) / frame / w.sum())
        rep = {"pauses_found": len(gaps), "aligned": "transcript",
               "cut_pauses_s": [round(segs[k + 1][0] - segs[k][1], 2) for k in range(N - 1)],
               "longest_unused_pause_s": 0.0,
               "rate_ratio": [round(float((e - b) / frame / exp[k]), 2) for k, (b, e) in enumerate(segs)],
               "max_cut_vs_words_s": round(max(max(abs(segs[k][1] - hints[k][1]), abs(segs[k][0] - hints[k][0])) for k in range(N)), 2)}
        return segs, rep
    w = np.array([_weights(t) for t in lines], float)
    pauses = sum(e - b for b, e in gaps)                      # silence inside the speech span
    rate = ((s1 - s0) - pauses * 0.35) / w.sum()              # frames per weight unit (keeps some pause time in lines)
    exp = w * rate

    def seg_cost(b, e, k):                                     # frames b..e spoken as line k
        d = e - b
        return ((d - exp[k]) / (0.22 * exp[k] + 25)) ** 2

    G = len(gaps)
    INF = 1e18
    # cost[k][g] = best cost with line k ending at gap g (k = 0..N-2)
    cost = np.full((N - 1, G), INF)
    back = np.zeros((N - 1, G), int)
    bonus = np.array([-1.2 * np.log((e - b) * frame / min_gap) for b, e in gaps])
    for g in range(G):
        cost[0, g] = seg_cost(s0, gaps[g][0], 0) + bonus[g]
    for k in range(1, N - 1):
        for g in range(k, G):
            best, arg = INF, -1
            for h in range(k - 1, g):
                if cost[k - 1, h] >= INF:
                    continue
                c = cost[k - 1, h] + seg_cost(gaps[h][1], gaps[g][0], k)
                if c < best:
                    best, arg = c, h
            cost[k, g] = best + bonus[g]
            back[k, g] = arg
    final = [cost[N - 2, g] + seg_cost(gaps[g][1], s1, N - 1) for g in range(G)]
    g = int(np.argmin(final))
    cuts = [g]
    for k in range(N - 2, 0, -1):
        g = back[k, g]
        cuts.append(g)
    cuts = cuts[::-1]
    bounds = [s0] + [x for c in cuts for x in gaps[c]] + [s1]
    segs = [(bounds[2 * k] * frame, bounds[2 * k + 1] * frame) for k in range(N)]
    rep = {"pauses_found": G, "cut_pauses_s": [round((gaps[c][1] - gaps[c][0]) * frame, 2) for c in cuts],
           "longest_unused_pause_s": round(max([(e - b) * frame for i_, (b, e) in enumerate(gaps) if i_ not in cuts] or [0]), 2),
           "rate_ratio": [round(float((e - b) / frame / exp[k]), 2) for k, (b, e) in enumerate(segs)]}
    return segs, rep


def snap_to_silence(a, segs, quiet_db=-40.0, run=0.15, reach=1.2):
    """Move every cut outward to real silence: a line starts after the last >= `run` s of quiet before it and ends at
    the first >= `run` s of quiet after it (searched up to `reach` s, never into the neighbour line).  The splitter can
    take a short dip inside a word for a pause ("One twenty-three" lost "One twen-"); this never lets a cut clip a word."""
    fr = int(0.01 * RATE)
    n = len(a) // fr
    db = 20 * np.log10(np.sqrt((a[:n * fr].reshape(n, fr) ** 2).mean(1)) + 1e-9)
    quiet = db < quiet_db
    need = int(run / 0.01)

    def quiet_run_ends_at(i):                     # frames i-need .. i-1 all quiet
        return i - need >= 0 and quiet[i - need:i].all()

    out = []
    for k, (b, e) in enumerate(segs):
        lo = out[-1][1] if out else 0.0
        hi = segs[k + 1][0] if k + 1 < len(segs) else len(a) / RATE
        i = int(b / 0.01)
        i0 = max(int(lo / 0.01) + 1, i - int(reach / 0.01))
        while i > i0 and not quiet_run_ends_at(i):
            i -= 1
        j = int(e / 0.01)
        j1 = min(int(hi / 0.01) - 1, j + int(reach / 0.01), n - need)
        while j < j1 and not quiet[j:j + need].all():
            j += 1
        nb, ne = min(b, i * 0.01), max(e, j * 0.01)
        if abs(nb - b) > 0.04 or abs(ne - e) > 0.04:
            print(f"split: line {k} cut moved to silence: start {b:.2f}->{nb:.2f}, end {e:.2f}->{ne:.2f}", flush=True)
        out.append((nb, ne))
    return out


def gemini_lines(lines, outdir, takes_dir, style, first=0, report="split_report.json"):
    """Whole script (or one voice group starting at script line `first`) -> one cached take -> per-line clips (also
    written to <out>/lines/NN.wav) and natural gaps."""
    prompt = gemini_prompt(lines, style)
    h = hashlib.sha1(f"gemini-full|{os.environ.get('GEMINI_TTS_MODEL', '')}|{VOICE}|{prompt}".encode()).hexdigest()[:16]
    p = os.path.join(takes_dir, f"gemini_full_{h}.wav")
    if os.path.exists(p) and os.path.getsize(p) < 4096:
        os.remove(p)
    if os.path.exists(p):
        print(f"gemini: using the cached take {os.path.basename(p)} (no request)")
    else:
        # never two requests closer than REQUEST_GAP seconds (rate limits; one request per voice group)
        stamp = os.path.join(takes_dir, ".last_gemini_request")
        if os.path.exists(stamp):
            wait = REQUEST_GAP - (time.time() - os.path.getmtime(stamp))
            if wait > 0:
                print(f"gemini: waiting {wait:.0f} s before the next request", flush=True)
                time.sleep(wait)
        open(stamp, "w").write(time.strftime("%Y-%m-%d %H:%M:%S"))
        synth_gemini(prompt, p)
        open(stamp, "w").write(time.strftime("%Y-%m-%d %H:%M:%S"))
    raw, sr = read_wav(p)
    a = resample(raw, sr)
    a, junk = strip_stream_junk(a)
    if junk:
        print(f"gemini: dropped {junk:.2f} s of non-speech junk at the end of the take")
    segs, rep = split_take(a, lines, hints=asr_line_times(p, a, lines))
    segs = snap_to_silence(a, segs)
    pad_in, pad_out = 0.03, 0.06                       # keep soft onsets / tails
    clips, gaps = [], []
    for k, (b, e) in enumerate(segs):
        # padding never reaches into the neighbour line (lines read back to back leave almost no pause)
        pi = min(pad_in, max(0.0, (b - segs[k - 1][1]) / 2)) if k > 0 else pad_in
        po = min(pad_out, max(0.0, (segs[k + 1][0] - e) / 2)) if k < len(segs) - 1 else pad_out
        clip = a[max(0, int((b - pi) * RATE)): min(len(a), int((e + po) * RATE))].copy()
        f_ = min(len(clip) // 4, int(0.008 * RATE))           # 8 ms raised-cosine edges: a cut inside speech never clicks
        if f_ > 1:
            r_ = 0.5 - 0.5 * np.cos(np.linspace(0, np.pi, f_))
            clip[:f_] *= r_
            clip[-f_:] *= r_[::-1]
        clips.append(clip)
        if k < len(segs) - 1:
            gaps.append(min(GAP_MAX, max(GAP_MIN, segs[k + 1][0] - e - pad_in - pad_out)))
    os.makedirs(os.path.join(outdir, "lines"), exist_ok=True)
    for k, c in enumerate(clips):
        write_wav(os.path.join(outdir, "lines", f"{first + k:02d}.wav"), c)
    rep.update({"take": os.path.basename(p), "take_seconds": round(len(a) / RATE, 2), "junk_dropped_s": junk,
                "first_line": first, "segments": [[round(b, 2), round(e, 2)] for b, e in segs], "style": style.strip()})
    json.dump(rep, open(os.path.join(outdir, report), "w"), indent=1)
    print("split:", json.dumps({k: rep[k] for k in ("pauses_found", "cut_pauses_s", "longest_unused_pause_s", "rate_ratio")}))
    return clips, gaps, pad_in, pad_out


def synth_elevenlabs(text, out_wav):
    key, vid = os.environ.get("ELEVENLABS_API_KEY"), os.environ.get("ELEVENLABS_VOICE_ID")
    if not key or not vid:
        sys.exit("ELEVENLABS_API_KEY and ELEVENLABS_VOICE_ID must be set - or use --engine piper")
    req = urllib.request.Request(f"https://api.elevenlabs.io/v1/text-to-speech/{vid}?output_format=mp3_44100_128",
                                 json.dumps({"text": text, "model_id": os.environ.get("ELEVENLABS_MODEL", "eleven_multilingual_v2")}).encode(),
                                 {"Content-Type": "application/json", "xi-api-key": key, "Accept": "audio/mpeg"})
    try:
        mp3 = urllib.request.urlopen(req, timeout=120).read()
    except urllib.error.HTTPError as e:
        sys.exit(f"ElevenLabs HTTP {e.code}: {e.read().decode('utf-8', 'replace')[:400]}")
    tmp = out_wav + ".mp3"
    open(tmp, "wb").write(mp3)
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", tmp, "-ac", "1", "-ar", str(RATE), out_wav], check=True)
    os.remove(tmp)


def take(text, engine, speaker, speed, takes_dir):
    h = hashlib.sha1(f"{engine}|{speaker}|{speed}|{VOICE if engine == 'gemini' else ''}|{text}".encode()).hexdigest()[:16]
    p = os.path.join(takes_dir, f"{h}.wav")
    if os.path.exists(p) and os.path.getsize(p) < 2048:      # truncated by an interrupted run
        os.remove(p)
    if not os.path.exists(p):
        if engine == "piper":
            synth_piper(text, p, speaker, speed)
        elif engine == "gemini":
            synth_gemini(text, p)                      # single-line take (auditions only; scripts use gemini_lines)
        elif engine == "elevenlabs":
            synth_elevenlabs(text, p)
        else:
            sys.exit(f"unknown engine {engine!r}")
    a, sr = read_wav(p)
    return trim_silence(resample(a, sr))


def main():
    global LEAD
    ap = argparse.ArgumentParser()
    ap.add_argument("script")
    ap.add_argument("outdir")
    ap.add_argument("--engine", default=os.environ.get("SHORTS_VOICE", "piper"))
    ap.add_argument("--speaker", type=int, default=int(os.environ.get("SHORTS_SPEAKER", DEFAULT_SPEAKER)))
    ap.add_argument("--speed", type=float, default=1.0)
    ap.add_argument("--audition", action="store_true")
    ap.add_argument("--tail", type=float, default=TAIL, help="silence after the last line (room for the music to fade out)")
    ap.add_argument("--lead", type=float, default=LEAD, help="silence before the first line (0 = the voice starts on frame 0)")
    ap.add_argument("--max-seconds", type=float, default=None,
                    help="tight mode: short lead/gaps/tail, inner pauses <= 0.12 s, tail noise cut, 0.3 s fade, sped up if still too long")
    ap.add_argument("--style", default=None, help="gemini delivery notes (default: <project>/voice_style.txt)")
    ap.add_argument("--gemini-voice", default=None, help="Gemini prebuilt voice (default Charon, the channel voice)")
    ap.add_argument("--kind", default=None, help='what the voice-over is for, in the gemini prompt ("long documentary video")')
    ap.add_argument("--chapter-gap", type=float, default=0.0, help="extra silence before the first line of every chapter but the first")
    ap.add_argument("--group-gap", type=float, default=0.3, help="silence between two voice groups (separate requests)")
    ap.add_argument("--gap-max", type=float, default=None, help="gemini: longest pause kept between two lines (default 0.40 s)")
    a = ap.parse_args()
    global KIND, VOICE
    if a.kind:
        KIND = a.kind
    if a.gemini_voice:
        VOICE = a.gemini_voice
    os.makedirs(os.path.join(a.outdir, "takes"), exist_ok=True)
    takes_dir = os.path.join(a.outdir, "takes")
    if a.audition:
        for sid in range(12):
            w = take("A jet engine sucks in air and squeezes it, then burns it with fuel.", "piper", sid, a.speed, takes_dir)
            write_wav(os.path.join(a.outdir, f"audition_speaker{sid:02d}.wav"), w)
        print("wrote", a.outdir + "/audition_speaker00..11.wav")
        return
    lines, groups, chapters = read_script(a.script)
    say = load_say(a.script)
    chap_starts = {c[0] for c in chapters if c[0] > 0}
    if not lines:
        sys.exit("script.txt has no lines")
    global GAP, GAP_MAX
    if a.gap_max:
        GAP_MAX = a.gap_max
    if a.max_seconds:
        a.lead, GAP, a.tail, GAP_MAX = min(a.lead, 0.12), 0.12, min(a.tail, 0.25), 0.15
    LEAD = a.lead
    chunks, meta, t = [np.zeros(int(a.lead * RATE), np.float32)], [], a.lead
    if a.engine == "gemini":
        style = a.style
        sp = os.path.join(os.path.dirname(os.path.abspath(a.script)), "voice_style.txt")
        if style is None and os.path.exists(sp):
            style = " ".join(l.strip() for l in open(sp, encoding="utf-8") if l.strip() and not l.startswith("#"))
        style = style or os.environ.get("GEMINI_TTS_STYLE") or DEFAULT_STYLE
        clips, gaps = [], []
        bounds = groups + [len(lines)]
        for gi in range(len(groups)):                  # one request per voice group (cached), split into its lines
            g0, g1 = bounds[gi], bounds[gi + 1]
            st = style + (" " + GROUP_NOTES[g0] if g0 in GROUP_NOTES else "")
            c_, g_, pad_in, pad_out = gemini_lines([spoken(x, say) for x in lines[g0:g1]], a.outdir, takes_dir, st, first=g0,
                                                   report="split_report.json" if len(groups) == 1 else f"split_report_g{gi}.json")
            clips += c_
            gaps += g_ + ([a.group_gap] if g1 < len(lines) else [])
        gaps = [g + (a.chapter_gap if (i + 1) in chap_starts else 0.0) for i, g in enumerate(gaps)]
        if a.max_seconds:
            clips = [tighten(c) for c in clips]
            clips[-1] = fade_tail(clips[-1])
            budget = a.max_seconds - 0.05 - LEAD - a.tail - sum(gaps)
            speech = sum(len(c) for c in clips) / RATE
            if speech > budget:
                f = min(1.35, speech / budget)
                print(f"tight: speeding the voice up x{f:.2f} to fit {a.max_seconds}s", flush=True)
                clips = [atempo(c, f, os.path.join(a.outdir, f"tmp{k}")) for k, c in enumerate(clips)]
            pad_in, pad_out = 0.02, 0.04
        for i, (text, w) in enumerate(zip(lines, clips)):
            # start / end = speech inside the clip (the clip carries pad_in / pad_out of room tone)
            meta.append({"id": i, "text": text, "start": round(t + pad_in, 3), "end": round(t + len(w) / RATE - pad_out, 3)})
            chunks.append(w)
            t += len(w) / RATE
            gap = gaps[i] if i < len(lines) - 1 else a.tail
            chunks.append(np.zeros(int(gap * RATE), np.float32))
            t += gap
    for i, text in enumerate(lines if a.engine != "gemini" else []):
        w = take(spoken(text, say), a.engine, a.speaker, a.speed, takes_dir)
        meta.append({"id": i, "text": text, "start": round(t, 3), "end": round(t + len(w) / RATE, 3)})
        chunks.append(w)
        t += len(w) / RATE
        gap = (GAP + (a.chapter_gap if (i + 1) in chap_starts else 0.0)) if i < len(lines) - 1 else a.tail
        chunks.append(np.zeros(int(gap * RATE), np.float32))
        t += gap
    voice = np.concatenate(chunks)
    write_wav(os.path.join(a.outdir, "voice.wav"), voice)
    json.dump({"duration": round(len(voice) / RATE, 3), "lines": meta,
               "chapters": [{"line": c[0], "tag": c[1], "title": c[2]} for c in chapters]},
              open(os.path.join(a.outdir, "lines.json"), "w"), indent=1)
    print(f"voice.wav {len(voice) / RATE:.1f}s, {len(lines)} lines ({a.engine})")


if __name__ == "__main__":
    main()
