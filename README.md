# SAVANNAH: STVR & CAD STUDY

## Listings, Capacity, & Calls

[Open the interactive map](https://michaelwoodc.github.io/savannah-stvr-cad-study/)

An interactive study of licensed Savannah short-term rental parcels, listing capacities and advertised amenities, with normalized recorded-address calls for service. 

[Listing size vs. calls line plots](size_plots/index.html) compare bedrooms and advertised guest capacity with citizen-initiated property, immediate residential-neighbor, and combined annual calls. Downloadable PNG/SVG plots, grouped data, parcel data, and normalized residential call records are included. Rebuild with `python plot_listing_size.py` (requires pandas and matplotlib). Each parcel counts once, using its largest known listing size; see the plot page for interpretation.

The 59% booking-occupancy adjustment is an adjustable scenario, via a slider in the left side menu. It is not observed property-specific occupancy or proof that a call occurred during a booked stay. Advertised guest capacity is distinct from that booking assumption. Listing capacity flags and keywords are screening evidence, not findings of violations or allegations of wrongdoing. 

Hotel and commercial calls are excluded from the residential statistical comparisons.

The repository contains the current standalone study, not all of the original files, which are available from other sources or via open records requests.

[AirDNA Savannah occupancy source](https://www.airdna.co/vacation-rental-data/app/us/georgia/savannah/overview). See `sources/` and the in-map attribution for municipal GIS and hotel sources. 
