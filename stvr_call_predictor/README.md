# STVR predictor from police calls

Scores each home by how much its police calls look like a short-term rental's. Trained on 4,363 Savannah homes (890 STVRs) and 21,181 citizen calls from September 27, 2016 to October 16, 2026.

## Does it work?

A little. Use it to decide which homes to check first, not to decide that a home is an STVR.

![Results](prediction_results.png)

AUC is the chance that a real STVR scores above a non-STVR: 0.50 is a coin flip, 1.00 is perfect. All tests are on blocks the model never saw.

| Predicting | Calls used | AUC (95% range) | Same homes only* | New district | STVRs in top 5% | At random |
|---|---|---|---|---|---|---|
| Any STVR | Property | 0.59 (0.56-0.61) | 0.59 | 0.58 | 35% | 20% |
| Any STVR | Property + neighbors | 0.57 (0.55-0.60) | 0.58 | 0.53 | 37% | 20% |
| 8+ guests | Property | 0.67 (0.63-0.72) | 0.67 | 0.68 | 17% | 5% |
| 8+ guests | Property + neighbors | 0.70 (0.65-0.74) | 0.65 | 0.72 | 16% | 4% |

*Only homes with their own address, so the two profiles can be compared fairly.

- **Best choice: `large_property_score`.** Large rentals stand out most, and it held up in districts it had not seen.
- **Neighbor calls do not add accuracy.** The 0.70 comes from telling condos from houses, not from neighbors' calls. The neighbor profile is still the only one that can score condo units.
- **The pattern:** STVRs have more noise calls (6.8 per 100 home-years, 12.7 for 8+ guests, 4.5 for other homes) and fewer domestic, threat and disturbance calls. The total number of calls tells you almost nothing. See `call_profiles.csv`.
- Also tried: calls from 2019 or 2022 on, random forests and boosted trees, exact call types and time of day. None was clearly better.

## Large STVRs with a given amenity

![Amenity test](amenity_test.png)

Checking the 10% of homes with the highest scores finds 16% of all STVRs and 30% of large ones; picking at random finds 10%. Asking for a large STVR with a particular amenity gives 28% to 42%, and the ranges all overlap, so no amenity clearly helps. Grill is highest, but it is the best of nine tries. Hot tubs and fire pits had too few large rentals to test. The large-STVR result is not just house size: comparing only homes with the same number of bedrooms, the AUC is still 0.67.

These are tests only (`amenity_test.py`, `amenity_test_results.csv`); `models.json` has no amenity models.

## Use it in another project

Copy `predict.py`, `features.py`, `addresses.py`, `models.json` and `call_types.json`. Scoring needs only pandas and numpy. Cleaning raw addresses also needs `usaddress-scourgify`; finding neighbors needs `shapely` and `pyproj`.

```
python predict.py --parcels parcels.csv --calls calls.csv --links links.csv --years 5 --out scores.csv
```

| File | Columns |
|---|---|
| parcels | `pin`, and `address` or `address_key`. Homes only: leave out commercial parcels and hotels. Optional `homes_at_address`, if some units in a building are missing from the table. |
| calls | `date`, `address` or `address_key`, and `call_type` (Savannah dispatch labels) or `category` (names in `features.py`). If there is an `initiation` column, only `Cit Initiated` calls are kept. |
| links | `pin`, `neighbor_pin`, both directions. `addresses.neighbor_links('parcels.geojson', pins)` builds this from a parcel map: homes that share a property edge. |

`--years` is how long the calls cover. Homes in the same building are linked automatically through their shared address.

The output has a score and a 0-100 rank for each of the four models. Property scores are blank for units in shared buildings, because calls there cannot be tied to one unit. **Go by the rank.** The raw score assumes STVRs are as common as in this study area (20% of homes, 4-5% for 8+ guests), so it will be too high where they are rarer.

## Limits

- STVR means licensed now or matched to a listing now. Unlicensed rentals nobody has matched are counted as non-STVRs, and calls from before a home became a rental are included.
- 443 homes were left out: 430 share an address with a shop, hotel or other non-home parcel, and 13 have no usable address.
- It learned one part of Savannah. Check it against known STVRs before using it in another city.
- Scores for individual addresses are not published here. A high score is not evidence that anyone is breaking a rule.

## Rebuild

From the study root:

```
python -m stvr_call_predictor.training_data
python -m stvr_call_predictor.train
python -m stvr_call_predictor.amenity_test
python -m processing.critical_plots
```
