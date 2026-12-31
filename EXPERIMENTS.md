# Lessons from earlier tracker experiments

These observations are from the December 2026 tracker studies. They describe different targets and cohorts. Use them to design experiments, not as directly comparable leaderboard scores.

## Match the target to the decision

The first model estimated a recent median slope, then compared similar fill levels and speeds. A seasonal logistic model added daily and weekday patterns. Requiring three readings and positive growth excluded many machines, especially during collection pauses. The later tree model accepts one reading and estimates the chance of reaching 100% before a decrease. Separately, four regressors estimate fill in the current cycle at 15, 30, 45 and 60 minutes.

A previous curve averaged levels after clearing with uninterrupted filling. A 90% starting level could then produce a steadily falling line. For a same-cycle curve, stop at the first 100% reading and exclude later horizons after an earlier drop. Test a separate clearing model if you want the unconditional future fill level. Report the support for each horizon.

## Distinguish detection from prediction

At machine 2466, 11 of 13 reported Full transitions in one test period had a prior 100% bin reading. A warning before a new saturation event is a different task from detecting an already full bin. Evaluate both, count repeated alerts for one episode only once and show lead time. Compare the forecast with a simple latest-reading rule.

The starter predicts status at a future instant. Its December preview had 853,571 known test windows. Full-state Brier scores were 0.0264 for the starter, 0.0282 for current-state frequencies and 0.0318 for persistence. Yet at the 30% threshold the starter issued zero warnings for 13,102 positive windows that started outside FULL. A lower threshold increases coverage but may create many false alarms. Use a separate validation period to choose a threshold and reserve the final week for testing.

## Missing data is part of the problem

In the tree-model audit, only 3,180 of 14,258 warnings had known follow-up. The known-outcome hit rate was 32.5%. Treating all unknowns as misses or hits gives bounds of 7.3% to 84.9%. Track the missing share by site, hour, starting level and time since last reading. Never turn missing outcomes into negatives by default.

At 2466 a historical trip replay based on status changes alone produced 28 ready visits out of 124 known. Checking repeated location scans gave 370 of 549. The public event files lack those repeated checks. Do not claim to reproduce that visit metric from this dataset.

## Ideas for contributors

1. Compare persistence, current-state frequencies and time-of-day models on the same rolling time splits. Add a held-out machine cohort.
2. Model time to saturation and time to a drop as competing outcomes. Carry uncertainty through long gaps and distinguish first hits from repeated full readings.
3. Estimate state duration and time since the last drop. Use only information available at departure. Test whether recent slopes add value beyond level and age.
4. Compare hourly, three-hour and daily estimates using future weeks. At 2879 overnight readiness was consistently lower than morning readiness, while at 2466 hourly estimates were less reliable. Pool sparse hours and report support.
5. Measure calibration, warning yield, recall, lead time and the fraction of machines with an estimate. Report errors for heavily used sites separately. Do not infer physical access or queue length from bin changes.
