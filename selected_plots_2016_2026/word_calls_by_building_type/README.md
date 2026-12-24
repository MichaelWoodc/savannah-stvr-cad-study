# Listing words and noise calls, by building type

Run `python selected_plots_2016_2026/word_calls_by_building_type/analyze.py` from the study root, after `word_call_associations/analyze.py`. Same method as that analysis, run separately for each building type so homes with yards are not compared with condos that rarely have one.

| Chart | Airbnbs | Noise calls |
|---|---|---|
| `houses_and_duplexes` | 194 | 164 |
| `free_standing_only` | 148 | 119 |
| `townhouses` | 151 | 124 |
| `houses_duplexes_townhouses` | 345 | 288 |
| `condos_and_apartments` | 85 | 72 |

**Result.** Among houses and duplexes, outdoor space (2.4 times) and swimming pools (2.4 times) go with more noise calls, and yards lean the same way (1.6 times). With this few homes, no word in any group stays clear after correcting for testing many words. Without the five busiest homes, outdoor space is 1.9 times and pools 1.3 times.

**Building types** come from 2025 Chatham County tax records:

- Free-standing: "Single Family Residence".
- Duplex: "Multi-Family" on a residential parcel. The records do not separate duplexes from three- or four-unit houses.
- Townhouse: "Town House / Condo" with more than one story. A few could be multi-level condos.
- Condos and apartments: one-story "Town House / Condo" units, "Low Rise Multiple", and property classes 352 and 3521.
- Five homes with no building type are left out.

Condos that share an address with other units are not in any chart, because calls cannot be tied to one unit. The condos here have their own address.

`results.csv` has every word, including those with too few homes or calls to estimate. Associations, not proof of cause.
