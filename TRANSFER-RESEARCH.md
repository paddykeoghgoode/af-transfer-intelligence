# Transfer research

The collector freezes the first qualifying arrival for each player, seller and buyer. Editorial reviews are keyed by the exact key from transfer-observations.json in transfer-reviews.json. Record completed (boolean for a completed move during the first 60 days), reviewed_at (UTC ISO timestamp after the horizon), reviewer and evidence (HTTPS link). A negative review requires evidence of the outcome. Missing news is never a negative. Never change the frozen row to fit a later story.

Rate estimates are observed completion frequencies for the first recorded source or byline, with Wilson 95% intervals. They measure outcomes of reported links, not journalistic honesty. Wait for 30 distinct reviewed cases and suppress rates when overdue cases would bias the sample. This is a research baseline, not a validated individual probability. Independent reporting still requires a shared claim and distinct editor-reviewed origins in WordPress.

The compatible ledger.json retains the old host allowlist. New consumers read ledger-expanded.json. Source-language links remain separate from English reports. Squad counts are dated Wikipedia position observations, not availability or club recruitment policy.

## Calibrated first-report estimates

For each qualifying move the raw score is its original publisher's historical 60-day completion frequency. Require 30 earlier reviews at that publisher. Assign that frequency to one of five fixed 20-point bands. Calibrate with the completion rate and Wilson interval for at least 30 earlier, reviewed predictions in the same band. Each earlier prediction uses only outcomes reviewed before its own observation. No same-day calibration outcomes, retrospective reclassification of the current article, syndicated copy predictions or completed transfers as negative examples. Only the exact first article for the same player and route can display an estimate. Withhold estimates for overdue reviews or an expired horizon. Validate against real settled cases as they accrue. The regression test is synthetic.
