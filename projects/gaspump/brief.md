# Brief: how a gas pump nozzle knows your tank is full

- Hero: an automatic shut-off fuel nozzle (brushed aluminium, black rubber grip) in a car's filler neck, with the fuel tank below, sliced in half.
- Hook: a 1 s flash-forward of the fuel covering the sensing hole and the valve snapping shut, then "This nozzle can't see inside your tank."
- Stages: 1) handle pivots on the plunger, which is locked by 3 balls held out by a pin; 2) fuel flows through the venturi and creates suction; 3) air sucked in through the hole near the tip kills that suction; 4) fuel covers the hole, the suction lifts the diaphragm and pin, the balls slip, the plunger drops and the spring slams the valve shut (Click).
- Length: set by the script (~81 s), Gemini voice, Unsealed Lab channel rules (CLAUDE.md).
- Ending: topping off spills fuel and pushes it into the vapor system; the last frame loops into the flash-forward.

## Facts

Every line was checked; none is wrong. The patent and EPA pages themselves could not be opened from this sandbox (the hosts are blocked by its network policy), so the checks below rest on search-engine extracts of those documents plus secondary sources that agree with them.

| Line | Check | Source |
|---|---|---|
| "can't see inside your tank... how does it know it's full?" / "No camera. No computer. Just springs, metal balls, and air." | The shut-off is purely mechanical: venturi vacuum, a diaphragm, a latch with balls, and springs. | US 2,582,195 (R. W. Duerr, OPW, filed 1950, granted 8 Jan 1952), "Automatic shutoff dispensing nozzle valve"; later OPW-type patents that cite it |
| "At rest, a spring holds the main valve shut." | The main poppet valve is spring-closed. | US 2,582,195; later citing patents ("a spring closes the main poppet valve") |
| "When you squeeze, the handle pivots on a part called the plunger." | The plunger is the pivot for the handle (lever) at its forward end. | Patents citing Duerr: "the plunger forms the pivot for the lever" |
| "Tiny metal balls lock that plunger in place." / "A thin pin in the middle pushes the balls outward, against a ledge." | Three balls in passages of the latch plunger, held outward by a latch retaining pin, lock the plunger against the body. | Patents citing Duerr: "a latch retaining pin ... disposed between three balls in passages of a latch plunger"; US 5,085,258 (ball latch / latch ring) |
| "So the pivot holds, the handle lifts the valve, and fuel rushes through." | With the plunger held, squeezing the handle lifts the valve stem. | Same |
| "Just past the valve, the fuel squeezes through a narrow gap called a venturi." / "That creates suction in a small chamber, sealed by a flexible diaphragm." | Duerr's claims: the discharge side of the main valve is constricted (a venturi) and a port at the constriction connects to a diaphragm chamber. Venturi (Bernoulli) suction. | US 2,582,195 claims; 1970s improvement patents ("an internal venturi throat ... all fuel passes through"); Hagerty and ScienceABC explainers |
| "But a thin tube runs from that chamber all the way down the spout." / "It ends at this tiny hole near the tip." / "Air gets sucked in through the hole, so the suction never builds up." | A tube in the spout links the vacuum chamber to an orifice near the discharge end; air drawn in relieves the vacuum. | US 2,582,195 (orifice near the discharge end + tube); Hagerty, ScienceABC, HowStuffWorks-type explainers |
| "Until it covers the hole." / "Now air can't get in, and the suction builds fast." / "It pulls the diaphragm up, and the diaphragm pulls the pin." | Liquid covering the opening cuts the air bleed, the low pressure lifts the diaphragm, and the diaphragm carries the latch pin. | Patents citing Duerr ("vacuum lifts the diaphragm"); 1970s venturi patent ("when liquid covers the opening ... the diaphragm lifts") |
| "The pin is thinner at one spot. As it slides up, the balls slip inward." | The pin has a tapered (reduced) portion; when it rises the balls can move inward. | Patents citing Duerr ("latch retaining pin with a tapered portion ... the taper lets the balls move inward") |
| "The plunger breaks free and drops. The handle loses its pivot." / "The spring slams the valve shut. Click." | The freed plunger drops the lever's pivot and the main spring closes the poppet. | Same; "the shut-off drops the lever's pivot" |
| "Even if you're still squeezing, the handle can't hold the valve open." | With the pivot dropped the lever cannot open the valve whatever its position. | Patent text: "so the lever cannot open the valve regardless of its position" |
| "Let go, and another spring pushes the plunger back up. The balls lock again." | Releasing the lever lets a spring return the plunger; the balls pass the latch ring and the pin re-extends. | US 5,085,258 |
| "So when it clicks, stop. Squeezing in more can spill fuel or damage your car's vapor system." | EPA: topping off can spill fuel and damage the vehicle's vapor recovery (evaporative) system. | EPA newsroom releases (1999, 2004): epa.gov/archive/epapages/newsroom_archive/newsreleases/714cf2672631269e852570d60070fe91.html and .../95efa29176fe1e1a852570d60070fa5c.html; Oregon DEQ; AAA |

Also checked: US 4,487,238 (M. Carder Industries, 1984, "Nozzle having improved low flow characteristics and poppet therefor") and US 7,255,140 B2 (Poli, 2007, "Fuel nozzle having improved hold-open clip", which the shut-off assembly releases) describe the same kind of nozzle. Only their titles and abstracts were reachable, and they do not contradict any line.
