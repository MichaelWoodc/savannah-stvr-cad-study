# Selected plot backup — 2026-12-11

This snapshot contains the current `1_selected_plots` folder, including plots marked `1_`, the word-association plots, explanatory data, and their generation scripts. The input snapshots used by the three recent `analyze.py` scripts are included under their original relative paths. Other site files are not changed by this backup.

From this backup directory, install NumPy, pandas, matplotlib, scipy and statsmodels, then run:

```
python 1_selected_plots/exploratory_call_comparisons/analyze.py
python 1_selected_plots/capacity_by_occupancy/analyze.py
python 1_selected_plots/word_call_associations/analyze.py
```

These scripts generate their outputs within their own subfolders. The older images directly inside `1_selected_plots` are preserved, but their exact generating scripts and historical inputs have not been verified; see `1_selected_plots/README_code_provenance.md`. `processing/expanded_associations.py` and `processing/plot_axes.py` are preserved as additional analysis code; rebuilding that full upstream analysis requires extra repository inputs. The nested folders contain methodology and caveats.

The underlying snapshots include listing and parcel details and are copied from data already present in this public repository.
