# How a siphon toilet flushes
- Topic: how a gravity (siphon-jet) toilet empties the bowl with no pump
- Promise: in about 35 seconds you see the four moves of every flush and why the S-shaped pipe is the real trick
- Stages: 1 Press (handle lifts the rubber flapper) - 2 Dump (tank water drops into the bowl) - 3 Siphon (the S-trap fills and pulls the bowl empty) - 4 Refill (flapper closes, float valve refills the tank)
- Hero: `projects/siphon-toilet/hero.py` (procedural close-coupled toilet: tank with flush valve, rubber flapper, overflow tube and ball-float fill valve; bowl, skirt and S-trap). Water flow lines in blue `#4db8ff`.
- Reveals: none for the hook, a half-section cutaway (the cut plane runs down the toilet's centre line) for every stage, so the S-trap and the tank parts read in profile. Per-shot `hero_args` set the flapper open/closed and the water levels.

## Facts
- "About six liters" per flush: US federal maximum for gravity-tank toilets is 1.6 gallons per flush = 6.06 L (DOE lists it as 6.0 L per flush), set by the Energy Policy Act of 1992, now 10 CFR 430.32(q). Source: US DOE, Water Closets (Flush Toilets), https://www.energy.gov/eere/buildings/water-closets-flush-toilets ; Low-flush toilet, https://en.wikipedia.org/wiki/Low-flush_toilet . Many newer US toilets (WaterSense, and states such as California) use 1.28 gal = 4.8 L, so "about six" is the legal maximum and typical of a standard US toilet, not every toilet.
- No pump / siphon: a gravity toilet's trapway fills completely with the flush water, the falling column in the outlet leg siphons the bowl, and the siphon breaks with a gurgle when air enters the trap. Mechanism only, no numbers.
- The water that stays in the trap after the flush is the trap seal that blocks sewer gas. Mechanism only, no numbers.
