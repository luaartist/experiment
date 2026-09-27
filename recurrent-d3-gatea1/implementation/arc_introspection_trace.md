# Introspection pass over arc_bridge_ls20_trace.md (frozen input, analysis-only)
# pattern vocabulary: exploring | perseveration | incumbency_lock | wall_bounce | state_freeze | reward_flat
step | action | pattern | rep nov flat stick | intervention
01 | UP | exploring | rep=0.0 nov=0.00 flat=0.00 stick=1 | continue ranked policy; log what varies.
02 | DOWN | exploring | rep=0.0 nov=0.00 flat=1.00 stick=1 | continue ranked policy; log what varies.
03 | LEFT | exploring | rep=0.0 nov=0.00 flat=1.00 stick=1 | continue ranked policy; log what varies.
04 | RIGHT | reward_flat | rep=0.0 nov=0.00 flat=1.00 stick=1 | all recent rewards equal: ranker has no signal. Sample each legal action once before trusting rank.
05 | UP | reward_flat | rep=0.0 nov=0.00 flat=1.00 stick=1 | all recent rewards equal: ranker has no signal. Sample each legal action once before trusting rank.
06 | DOWN | reward_flat | rep=0.0 nov=0.00 flat=1.00 stick=1 | all recent rewards equal: ranker has no signal. Sample each legal action once before trusting rank.
07 | LEFT | reward_flat | rep=0.0 nov=0.00 flat=1.00 stick=1 | all recent rewards equal: ranker has no signal. Sample each legal action once before trusting rank.
08 | RIGHT | reward_flat | rep=0.0 nov=0.00 flat=1.00 stick=1 | all recent rewards equal: ranker has no signal. Sample each legal action once before trusting rank.
09 | UP | reward_flat | rep=0.0 nov=0.00 flat=1.00 stick=1 | all recent rewards equal: ranker has no signal. Sample each legal action once before trusting rank.
10 | DOWN | reward_flat | rep=0.0 nov=0.00 flat=1.00 stick=1 | all recent rewards equal: ranker has no signal. Sample each legal action once before trusting rank.
11 | UP | reward_flat | rep=0.0 nov=0.00 flat=1.00 stick=1 | all recent rewards equal: ranker has no signal. Sample each legal action once before trusting rank.
12 | LEFT | state_freeze | rep=0.0 nov=0.96 flat=0.00 stick=1 | room 10->10 fixed while frames change: drive saturated. Vary action class to re-seed the drive.
13 | RIGHT | reward_flat | rep=0.0 nov=0.00 flat=0.88 stick=1 | all recent rewards equal: ranker has no signal. Sample each legal action once before trusting rank.
14 | DOWN | reward_flat | rep=0.0 nov=0.00 flat=0.88 stick=1 | all recent rewards equal: ranker has no signal. Sample each legal action once before trusting rank.
15 | RIGHT | reward_flat | rep=0.0 nov=0.00 flat=0.88 stick=1 | all recent rewards equal: ranker has no signal. Sample each legal action once before trusting rank.
16 | RIGHT | reward_flat | rep=0.5 nov=0.00 flat=0.88 stick=1 | all recent rewards equal: ranker has no signal. Sample each legal action once before trusting rank.
17 | UP | reward_flat | rep=0.0 nov=0.00 flat=0.88 stick=1 | all recent rewards equal: ranker has no signal. Sample each legal action once before trusting rank.
18 | UP | reward_flat | rep=0.5 nov=0.00 flat=0.88 stick=1 | all recent rewards equal: ranker has no signal. Sample each legal action once before trusting rank.
19 | RIGHT | incumbency_lock | rep=0.0 nov=0.96 flat=0.12 stick=1 | RIGHT wins on count/conf, not evidence. Force one untried or least-sampled action before re-ranking.
20 | DOWN | incumbency_lock | rep=0.0 nov=0.00 flat=0.75 stick=1 | DOWN wins on count/conf, not evidence. Force one untried or least-sampled action before re-ranking.

# pattern counts: {'exploring': 3, 'reward_flat': 14, 'state_freeze': 1, 'incumbency_lock': 2}
