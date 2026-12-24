# Plots using 2016-2026 calls

**Which homes are included.** Police records give a building address. Where several parcels share one address (mostly condos), a call cannot be tied to one unit, so the study credits it to none. These 1,181 of 4,806 homes are unmeasured, not quiet. Every analysis in this folder leaves them out; `processing/measurable_homes.py` builds the list. Results published before December 24, 2026 counted them as homes with zero calls, which lowered the averages for small rentals and for homes without a license, and overstated the links between outdoor amenities and noise calls.

Older plots elsewhere in the study have not been changed.

Run `capacity_by_occupancy/analyze.py` first, then the others in any order.
