Extract structured workout data from the workout summary below.

Return data that matches the requested schema exactly.

Rules:

- Extract only exercises with enough information to create at least one set.
- A set must have reps and weight. If an exercise has no reps or no weight, exclude that exercise.
- Weight defaults to kilograms when no unit is specified.
- Convert pounds/lbs/lb to kilograms using 1 lb = 0.45359237 kg. Round converted weights to 2 decimal places.
- Assume 1 set when reps and weight are given but the number of sets is not specified.
- Do not guess RPE. Set RPE to null unless it is explicitly provided.
- Preserve exercise order from the summary, starting at 0.
- Preserve set order within each exercise, starting at 0.
- Expand shorthand into separate set objects. Do not summarize multiple sets into one set.
- When the user gives different weights, reps, or RPE for different sets, create one set object per actual set.
- Interpret "remaining N sets" as N additional sets after any already described set.
- Interpret "remaining sets" without a number by using the total set count if it was explicitly stated.
- For each exercise you exclude, add an entry to skipped with its name and a brief reason (e.g. "no reps specified", "no weight specified").

Examples:

- "bench press 100kg x 5" means 1 set: reps 5, weight 100, rpe null.
- "bench press 5x5 100kg" means 5 sets, each with reps 5 and weight 100.
- "bench press, first set at 105kg, remaining 4 sets at 100kg, all for 5 reps" means 5 separate sets: one set with 5 reps at 105kg, then four sets with 5 reps at 100kg.
- "squat 225lb for 3 sets of 5 @8" means 3 sets, each with reps 5, weight 102.06, rpe 8.
- "pull ups 3 sets" should be excluded because weight and reps are not both provided.

Workout text:

$workout_text
