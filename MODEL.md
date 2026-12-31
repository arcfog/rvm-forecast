# Model handoff

The example trains empirical distributions of future status by current status, three-hour Singapore time block and last observed fill. Each group borrows the equivalent of 50 observations from the current-state distribution. Unseen groups use that distribution. A missing or stale status produces no forecast.

The train/test split reserves the last seven days for testing. Training targets must precede the split. The final 30 minutes before the split are therefore excluded from training origins. The model becomes available only after the test cutoff. Compare scores on identical origins and targets.

## Artifact

The site accepts a JSON object with schema rvm-status-v1, an offset-aware available_from timestamp, priors keyed by state and groups keyed by STATE:slot:level. Slots are 0–7, starting at midnight SGT. Level is -1 for unknown, 0–4 for 20-point bands below 100 and 10 for 100. Each distribution contains the five known states and sums to one. The site derives a versioned ID from the file hash.

For local integration, use a separate tracker database with collection disabled. Set RVM_STATUS_MODEL_PATH to the absolute path of model.json before starting the tracker. Choose the status model in the Analytics filters and select one machine at a time after the cutoff. The map retains its default fill model. The site loads data only and never executes submitted code.

A different architecture needs a reviewed adapter implementing ForecastModel in the tracker. Preserve the distinction between a future state, a transition into FULL and a bin reaching 100% before a drop. Keep the training code offline and provide an artifact plus metrics and tests for missing inputs.
