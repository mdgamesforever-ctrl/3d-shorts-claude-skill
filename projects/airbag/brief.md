# Airbag - brief

**Hero:** a driver airbag in a steering wheel (cutaway of the module), plus an empty test car hitting a concrete barrier
and the control unit with its MEMS crash sensor. **Hook:** the cover splitting and the bag bursting out (flash-forward).
**Stages:** crash and sensing -> the igniter lights the propellant -> gas through the filter fills the bag and splits
the cover -> full in ~30 ms -> the vents let it go soft; powder drifts out.
**Length:** set by the user's script (17 lines, 201 words): 60.6 s with the Gemini take.

## Fact check (every line)

The source pages themselves (Scientific American, IIHS, NHTSA, Google Patents, ACS) cannot be opened from this
machine (network policy), so each claim was checked against search-result extracts of those pages and related ones.
No line is clearly wrong; the notes say where the script simplifies.

| # | Claim in the script | Verdict | Source (short) |
|---|---|---|---|
| 0 | A small explosive is hidden in the steering wheel | OK: the inflator is a pyrotechnic gas generator (igniter + propellant) in the hub | SciAm "How do air bags work?" (Merola); US6247722 |
| 1 | The car stops almost instantly | OK: a barrier crash is over in ~0.1 s | NHTSA frontal air bag pages; IIHS "Airbags" |
| 2 | A tiny sensor feels the sudden stop | OK: crash sensors are accelerometers (MEMS in the control unit, plus satellite sensors) | NHTSA; IIHS |
| 3 | Slows faster than brakes ever could -> a computer sends a signal | OK: deployment needs a crash equal to ~8-14 mph (13-23 km/h) into a rigid wall; the control unit decides in ~15-30 ms. Hard braking is ~1 g, a crash tens of g | NHTSA ("moderate to severe", 8-14 mph); IIHS (10-12 mph unbelted, ~16 mph belted) |
| 4 | The igniter heats up and lights a charge of solid propellant | OK: a current pulse (~1-3 A) heats a bridge wire that sets off the igniter charge, which lights the generant | squib / initiator patents; SciAm |
| 5 | It burns in a flash, turning into a burst of nitrogen gas | OK, simplified: azide makes nitrogen; guanidine nitrate generants make mostly nitrogen plus CO2 and water vapour | SciAm (130 g NaN3 -> 67 L N2); US5538567, US5985060 |
| 6 | Older airbags used sodium azide; many newer ones use guanidine nitrate | OK | PBS / ACS on azide replacement; generant patents |
| 7 | Gas rushes through a metal filter that cools it and traps the burning bits | OK: the wire-mesh filter cools the gas and traps slag / particulates | US5665131 ("Inflator filter made of wrapped mesh"), US6065774, US7559146 |
| 8 | The folded nylon bag fills and pushes on the wheel cover | OK: woven nylon 6,6 cushion, folded in the module behind the cover | SciAm; owner's manuals |
| 9 | The cover has a hidden weak line and splits open there | OK: tear seams moulded into the inside of the cover, invisible from outside, separate when the bag pushes | US6247722 ("Air bag cover with hidden tear seams") |
| 10 | Fully inflated in about thirty milliseconds | OK: SciAm gives ~30 ms from detection to full inflation; other sources give 20-50 ms | SciAm; ACS ("30 ms, occupant contact ~50 ms") |
| 11 | Several times faster than a blink | OK: a blink lasts 100-400 ms, so 30 ms is ~3-13x faster | Harvard BioNumbers 100706; UCL (100-150 ms) |
| 12 | A rock-hard bag would hurt, so it has holes in the back | OK: vent holes in the rear panel let gas out under load | US5603526 ("Pressure vent for air bag cushion"); driver-airbag patents with rear-panel vents |
| 13 | When something presses in, gas escapes and the bag goes soft | OK | US5603526; SciAm |
| 14 | It deflates almost right away | OK: within ~0.1-0.2 s | SciAm; NHTSA |
| 15 | The smoke is mostly powder, cornstarch or talc packed with the bag | OK: manuals say cornstarch or talcum powder (lubricant) plus small amounts of sodium compounds from the propellant; non-toxic | Ford owner's manuals; Kia owner's manual |
| 16 | A tiny explosion, timed perfectly, turns a crash into a cushion | Summary line | - |

## How the picture follows the facts

- Slow motion with an on-screen clock (ms since ignition): igniter 0 ms, propellant burning ~0-26 ms, cover loaded
  ~5-9 ms, seam splits ~9.6 ms, bag full at 30 ms; then gentler slow motion for the venting.
- The cloth is a real cloth simulation (Blender cloth with pressure and self-collision, `bake_bag.py`): the flat
  two-panel bag is folded side-to-centre, then top and bottom, and bursts out through the opening flaps.
- Only objects: the car is empty, and a padded crash-test block (not a person or dummy) presses into the bag.

## Sounds (all synthesised in `engine/audio/sfx.py`, nothing from a library)

- `crunch` - the car into the barrier from outside: low body thump, ~0.4 s of sheet-metal buckling transients with
  dull panel rings, headlight glass, through a 2.6 kHz low-pass (muffled).
- `crack` - the igniter: 0.3 ms broadband step, 2-9 kHz burst, hollow knock of the steel can, short metallic ring.
- `whump` - the inflation, slowed with the picture: deep boom rising 40 -> 75 Hz then sagging, nylon panels slapping
  taut, soft gas roar.
- `vent` - gas jetting from the vents (and, much quieter, gas leaving the burning tablets): turbulent jet noise.
- Music: the engine's curious light-beat bed, ducked under the voice. No whoosh, hit, rise or tick effects.
