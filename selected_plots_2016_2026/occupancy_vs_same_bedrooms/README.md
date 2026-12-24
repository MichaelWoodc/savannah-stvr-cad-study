# Guest capacity vs. non-rental homes with the same bedrooms

Run `python selected_plots_2016_2026/occupancy_vs_same_bedrooms/analyze.py` from the study root.

- `guests_vs_same_bedrooms`: Airbnbs at each minimum guest count, against non-rental homes with the same mix of bedrooms. At 8+ guests, noise calls are 2.7 times as high (95% range 1.7 to 4.0).
- `guests_per_bedroom`: Airbnbs that advertise more than 2 guests per bedroom plus 1 have 3.4 times the noise calls of same-bedroom homes (2.2 to 5.0). Airbnbs at or under that line have 1.5 times (1.1 to 2.1).
- `same_bedrooms`: all Airbnbs against non-rental homes, by bedroom count.

**Method.** 414 Airbnbs and 2,734 homes with no license or matched listing. Homes are compared only with the same number of bedrooms (6 or more is one group), and multi-unit buildings only with multi-unit buildings. Unlike `size_matched_comparison`, square footage, zoning and location are not matched. Intervals resample both sides.

**Checks** (in `results.csv`). The guests-per-bedroom result is similar with a cutoff of 2 per bedroom (3.2 times) or 2 per bedroom plus 2 (3.3 times). It is weaker using the bedroom count on the listing instead of county records (2.4 times), and without the two busiest Airbnbs (2.6 times). The cutoff was chosen while exploring the data.

**Limits.** County bedroom counts can be out of date. Listings are current but applied to all years. Homes that share an address with others (mostly condos) are left out. Associations, not proof of cause.
