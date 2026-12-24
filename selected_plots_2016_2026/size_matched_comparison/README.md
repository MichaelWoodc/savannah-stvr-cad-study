# Airbnbs vs. non-rental homes of the same size

Run `python selected_plots_2016_2026/size_matched_comparison/analyze.py` from the study root, after `capacity_by_occupancy/analyze.py`.

**Property size** comes from 2025 Chatham County tax records (`processed_data/property_size/assessor_property_size.csv`): bedrooms, full and half baths, and living area. Properties missing any of these are left out.

**Matching.** Each Airbnb gets up to 5 homes with no rental license and no matched listing. They must be the same building type, within 1 bedroom, 1 bath and 30% of the square footage. The main version also requires the same zoning and a distance of 800 m or less. A third version uses only homes with no property tax exemption on record, which removes most owner-lived-in homes. An Airbnb needs at least 2 such homes. A home can be used for more than one Airbnb. Intervals resample the matched sets.

**Check.** `regression_results.csv` uses every property at once, adjusting for size, building type and zoning.

**Calls.** Citizen calls at the property itself, per 100 property-years. Party-house calls are noise, disturbance / nuisance and fights. Parking is not included.

**Limits.** Listings, licenses and property records are current but applied to all years. Some comparison homes may be unlicensed or unmatched rentals. Associations, not proof of cause.
