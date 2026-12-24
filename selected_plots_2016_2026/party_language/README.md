# Party and event language in listings vs. calls

Run `python selected_plots_2016_2026/party_language/analyze.py` from the study root, after `processing.expanded_associations`.

Groups come from the saved call-blind text model in `party_sentiment/` and its wording. "Markets events / gatherings" needs a score of 0.8 or more and a sentence that affirmatively markets events; most say things like "ideal for reunions or bridal parties", not "parties welcome". "Bans parties / limits noise" needs an explicit rule sentence and a score of 0.5 or more. A rental with both kinds of text counts as marketing events. Everything else is "says neither".

Calls are the 15 nuisance and crime categories covered in every year, 2016-09-27 to 2026-10-16. Listing text is current, so early years include time before some homes were rentals; the adjusted plot repeats the result in shorter windows for that reason. Neighbor-inclusive counts can repeat a call across nearby rentals. These are associations, not proof of cause.
