# Most critical plots

Copies of the key plots, using citizen calls from September 27, 2016 to October 16, 2026 unless noted. Plots 1 to 6, 8 and 9 leave out homes that share an address with other parcels (mostly condos), because calls cannot be tied to one unit. All show associations, not proof of cause.

To refresh them after a rebuild, run `python -m processing.critical_plots` from the study root.

## Party house calls vs similar homes

The controlled comparison. Airbnbs against non-rental homes of the same size, type and area. At 8+ guests, noise calls are 2.9 times as high and party-house calls 2.3 times; other calls are about the same.

![1_party_house_calls_vs_similar_homes](1_party_house_calls_vs_similar_homes.png)

Source: [selected_plots_2016_2026/size_matched_comparison/airbnb_vs_similar_homes.png](../selected_plots_2016_2026/size_matched_comparison/airbnb_vs_similar_homes.png)

## Party house calls by guest capacity

Noise, disturbance and fight calls by guest capacity. The dashed line is homes without a rental license. Not adjusted for home size. The jump at 13 to 14 guests rests mainly on two properties. Parking covers only January 1 to September 20, 2024.

![2_party_house_calls_by_guest_capacity](2_party_house_calls_by_guest_capacity.png)

Source: [selected_plots_2016_2026/party_house_calls/party_house_calls_direct.png](../selected_plots_2016_2026/party_house_calls/party_house_calls_direct.png)

## Noise calls by guest capacity

Noise and loud-party calls only, by advertised guests. The same two properties drive the jump at 13 to 14.

![3_noise_calls_by_guest_capacity](3_noise_calls_by_guest_capacity.png)

Source: [selected_plots_2016_2026/capacity_by_occupancy/noise_loud_party_direct_advertised_airbnb_matched.png](../selected_plots_2016_2026/capacity_by_occupancy/noise_loud_party_direct_advertised_airbnb_matched.png)

## Amenity words and calls

Listing words and noise calls at the property, adjusted for guest capacity, license count and permit type. Only outdoor space (2.4 times) stays clear after correcting for testing many words.

![4_amenity_words_and_calls](4_amenity_words_and_calls.png)

Source: [selected_plots_2016_2026/word_call_associations/direct_all.png](../selected_plots_2016_2026/word_call_associations/direct_all.png)

## Amenity words houses and duplexes

The same comparison for free-standing houses and duplexes only. Outdoor space and pools lean toward more noise calls (2.4 times each), but with 194 homes no single word is clear. Townhouses and condos have their own charts in the source folder.

![5_amenity_words_houses_and_duplexes](5_amenity_words_houses_and_duplexes.png)

Source: [selected_plots_2016_2026/word_calls_by_building_type/houses_and_duplexes.png](../selected_plots_2016_2026/word_calls_by_building_type/houses_and_duplexes.png)

## Party and event language

Listings that market events, ban parties or say neither. Event listings do not show more calls; they show fewer noise calls, but that rests on 32 rentals and 19 calls. Party bans look about the same as saying neither.

![6_party_and_event_language](6_party_and_event_language.png)

Source: [selected_plots_2016_2026/party_language/party_language_adjusted_direct.png](../selected_plots_2016_2026/party_language/party_language_adjusted_direct.png)

## Predicting stvrs from calls

How well police calls alone pick out short-term rentals. Better than chance, but most flagged homes are not STVRs.

![7_predicting_stvrs_from_calls](7_predicting_stvrs_from_calls.png)

Source: [stvr_call_predictor/prediction_results.png](../stvr_call_predictor/prediction_results.png)

## Guest capacity vs same bedrooms

Airbnbs by guest capacity against non-rental homes with the same number of bedrooms. At 8+ guests, noise calls are 2.7 times as high.

![8_guest_capacity_vs_same_bedrooms](8_guest_capacity_vs_same_bedrooms.png)

Source: [selected_plots_2016_2026/occupancy_vs_same_bedrooms/guests_vs_same_bedrooms.png](../selected_plots_2016_2026/occupancy_vs_same_bedrooms/guests_vs_same_bedrooms.png)

## Guests per bedroom

Airbnbs that advertise more than 2 guests per bedroom plus 1 have 3.4 times the noise calls of homes with the same bedrooms. Airbnbs under that line have 1.5 times.

![9_guests_per_bedroom](9_guests_per_bedroom.png)

Source: [selected_plots_2016_2026/occupancy_vs_same_bedrooms/guests_per_bedroom.png](../selected_plots_2016_2026/occupancy_vs_same_bedrooms/guests_per_bedroom.png)

## Predicting large stvrs by amenity

How many STVRs are found by checking the 10% of homes the model scores highest. Large STVRs are easier to find than STVRs in general. Adding an amenity makes no clear difference.

![10_predicting_large_stvrs_by_amenity](10_predicting_large_stvrs_by_amenity.png)

Source: [stvr_call_predictor/amenity_test.png](../stvr_call_predictor/amenity_test.png)
