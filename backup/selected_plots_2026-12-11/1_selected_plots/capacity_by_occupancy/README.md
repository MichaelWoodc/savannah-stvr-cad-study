# Capacity, permit occupancy type and calls

Run `python 1_selected_plots/capacity_by_occupancy/analyze.py` from the study root.

Rates are citizen-initiated calls per 100 calendar parcel-years for 2024-09-21 through 2026-10-16, with no occupancy adjustment. The later CAD extract is filtered; complete category coverage is not established. Baselines use residential parcels with no listed license or verified listing, and use the same direct, neighbor-only, or combined scope as the plotted series.

Each point is a minimum capacity: for instance, 8+ includes properties at 10+. Threshold groups overlap and lines are descriptive. Plots omit points with fewer than 10 focal parcels; the CSV retains all points. Owner and non-owner refer to certificate type, not independently verified occupancy. Parcels with mixed or unknown permit types are excluded from the plotted lines but retained in the CSV.

Advertised capacity is the maximum current guest count among verified Airbnb listings on a parcel and is available only for the matched cohort. Licensed capacity is the sum of known maximum occupancies across the parcel's eligible permits, and thus may represent multiple rental units; missing capacity causes exclusion. A single-permit sensitivity set is supplied. The full licensed cohort uses the older 991-parcel map inventory; five parcels lack matching current normalized permits and are excluded. The Airbnb matched set includes two verified parcels not marked licensed in that snapshot. Permit classifications and capacities come from the normalized license file joined by permit number, so current certificate attributes need not describe the entire call period.

Combined rates divide calls at each focal parcel and its residential border neighbors by the total focal-plus-neighbor parcel memberships and calendar years; the baseline uses the same calculation around comparison homes. Neighbor rates use residential border-neighbor parcel memberships. Neighboring parcels and calls can repeat across focal properties; calls at a neighbor are not established to have been caused by a rental. None of these curves are causal or statistically adjusted.
