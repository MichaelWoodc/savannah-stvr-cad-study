# Code and provenance for the selected plots

The two selected PNGs were already present when this folder was inspected. Their exact generating scripts and matching source-data snapshot have not been identified in this workspace. The scripts in `related_analysis_code` are copies of related study code, not verified generators of these exact PNGs; they depend on files and Python modules in the parent study project.

- `expanded_associations.py`: extracts features and fits capacity-adjusted individual-feature models, then makes forest plots. Its current source data and plots differ from `keyword_associations_adjusted.png` (for example, the selected image labels outdoor space n=341, while the current final model has n=286).
- `final_call_groups.py`: constructs direct and combined call groups and fits adjusted models for the current audited cohort.
- `plot_listing_size.py`: summarizes direct and residential-neighbor calls by advertised parcel capacity.
- `direct_listing_analysis.py`: creates historical listing capacity threshold plots, including occupancy-adjusted rates. Its direct-call scope differs from the selected capacity image, which labels its calls direct plus residential border-neighbor calls.

Do not use these scripts as evidence that either selected image has been exactly reproduced. The selected PNGs are unchanged. Identifying their original source code or matching data snapshot is necessary to reproduce them accurately.
