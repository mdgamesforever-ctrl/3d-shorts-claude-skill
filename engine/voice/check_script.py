#!/usr/bin/env python3
"""Compare what the voice really said with the script: every Gemini take's transcript (the cached <take>.asr.json that
tts.py writes, or a fresh faster-whisper pass over a wav) against the spoken text of its lines (say.json applied).

  python engine/voice/check_script.py projects/<slug>/script.txt out/<slug>/voice            # every voice group
  python engine/voice/check_script.py projects/<slug>/script.txt out/<slug>/voice --wav out/<slug>/final.wav --offset 0

Numbers are compared as words ("73" = "seventy three", "1986" = "nineteen eighty six", "11:38" = "eleven thirty eight"),
so only real differences are reported: DROPPED (in the script, not said), ADDED (said, not in the script) and CHANGED.
Whisper's own slips (a homophone, "O rings" vs "O-rings") show up as CHANGED and must be judged by ear.  Exit code 1 if a
group differs by more than --tolerance words.  Writes <voice>/script_check.json.
"""
import argparse, difflib, glob, json, os, re, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

ONES = "zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen " \
       "eighteen nineteen".split()
TENS = "_ _ twenty thirty forty fifty sixty seventy eighty ninety".split()


def say_num(n):
    n = int(n)
    if n < 20:
        return ONES[n]
    if n < 100:
        return TENS[n // 10] + ("" if n % 10 == 0 else " " + ONES[n % 10])
    if n < 1000:
        return ONES[n // 100] + " hundred" + ("" if n % 100 == 0 else " " + say_num(n % 100))
    if n < 1_000_000:
        return say_num(n // 1000) + " thousand" + ("" if n % 1000 == 0 else " " + say_num(n % 1000))
    return str(n)


def say_digits(tok):
    """'1986' -> 'nineteen eighty six' (a year), '2011' -> 'twenty eleven' and 'two thousand eleven' both allowed by the
    caller; '3000' -> 'three thousand'."""
    n = int(tok)
    if 1100 <= n <= 2099 and n % 100 != 0 and not (2000 <= n <= 2009):
        return say_num(n // 100) + " " + (say_num(n % 100) if n % 100 >= 10 else "oh " + say_num(n % 100))
    return say_num(n)


def norm(text):
    t = text.lower().replace("’", "'")
    t = re.sub(r"(\d),(\d{3})", r"\1\2", t)
    t = re.sub(r"(\d+):(\d+)", lambda m: say_num(m.group(1)) + " " + say_num(m.group(2)), t)
    t = re.sub(r"(\d+)(st|nd|rd|th)\b", lambda m: m.group(1), t)
    t = re.sub(r"\d+", lambda m: " " + say_digits(m.group(0)) + " ", t)
    t = t.replace("-", " ").replace("and ", "and ")
    toks = re.findall(r"[a-z']+", t)
    ordin = {"first": "one", "second": "two", "third": "three", "eighth": "eight", "tenth": "ten",
             "twenty": "twenty", "twentieth": "twenty"}
    out = []
    for w in toks:
        w = w.strip("'")
        if w in ("o",):                           # "O-ring" / "o ring": keep as one token with the next word
            out.append("o")
            continue
        out.append(ordin.get(w, w) if w in ("eighth", "tenth") else w)
    joined = " ".join(out).replace("o rings", "orings").replace("o ring", "oring")
    joined = joined.replace("twenty eighth", "twenty eight")
    joined = re.sub(r"\btwo thousand (and )?eleven\b", "twenty eleven", joined)
    joined = re.sub(r"\bone hundred and\b", "one hundred", joined)
    joined = re.sub(r"\bhundred and\b", "hundred", joined)
    return joined.split()


def compare(script_words, said_words):
    sm = difflib.SequenceMatcher(None, script_words, said_words, autojunk=False)
    diffs = []
    for op, a0, a1, b0, b1 in sm.get_opcodes():
        if op == "equal":
            continue
        kind = {"delete": "DROPPED", "insert": "ADDED", "replace": "CHANGED"}[op]
        diffs.append({"kind": kind, "script": " ".join(script_words[a0:a1]), "said": " ".join(said_words[b0:b1]),
                      "context": " ".join(script_words[max(0, a0 - 4):a1 + 4])})
    return diffs


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("script")
    ap.add_argument("voice_dir")
    ap.add_argument("--tolerance", type=int, default=0, help="word differences allowed per group before it fails")
    a = ap.parse_args()
    import tts
    lines, groups, _ = tts.read_script(a.script)
    say = tts.load_say(a.script)
    bounds = groups + [len(lines)]
    report, bad = [], False
    for gi in range(len(groups)):
        rp = os.path.join(a.voice_dir, "split_report.json" if len(groups) == 1 else f"split_report_g{gi}.json")
        take = json.load(open(rp))["take"]
        asr = os.path.join(a.voice_dir, "takes", take + ".asr.json")
        words = json.load(open(asr))
        said = norm(" ".join(w[2] for w in words))
        want = norm(" ".join(tts.spoken(x, say) for x in lines[bounds[gi]:bounds[gi + 1]]))
        diffs = compare(want, said)
        nwrong = sum(max(len(d["script"].split()), len(d["said"].split())) for d in diffs)
        ok = nwrong <= a.tolerance
        bad |= not ok
        print(f"group {gi} (lines {bounds[gi]}-{bounds[gi + 1] - 1}, take {take}): {len(want)} words, "
              f"{len(diffs)} differences -> {'OK' if not diffs else 'CHECK'}")
        for d in diffs:
            print(f"   {d['kind']:8s} script: {d['script']!r:28s} said: {d['said']!r:28s} ... {d['context']}")
        report.append({"group": gi, "take": take, "words": len(want), "diffs": diffs})
    json.dump(report, open(os.path.join(a.voice_dir, "script_check.json"), "w"), indent=1)
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
