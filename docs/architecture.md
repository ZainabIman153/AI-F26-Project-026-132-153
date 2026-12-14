# FitPlan AI Architecture

FitPlan AI is a local Tkinter application. Run it from the repository root so its relative dataset and report paths resolve correctly.

## Application flow

1. `python ui_tkinter.py` or `python login_tkinter.py` displays the shared `LoginScreen`. Users create an account before their first sign-in; account creation automatically signs them in.
2. `modules/accounts.py` authenticates accounts and stores salted password hashes, the latest profile, generated-plan history, and daily water totals in a local SQLite database. `FitPlanApp` restores the signed-in user's saved profile and today's water progress.
3. Generating a plan calls `validate_user_profile`, `build_fitplan`, then `render_outputs`. The profile-first UI reveals its summary, selectable day-by-day plan, and interactive grocery checklist after generation; eligible plans are also recorded in that user's history.
4. For eligible profiles, `render_outputs` saves the report to `my_fitplan.md` in UTF-8.

## Module responsibilities

- `ui_tkinter.py` contains both `LoginScreen` and `FitPlanApp`. It handles input controls, display, error dialogs, and calls the planning modules; it does not calculate nutrition targets or filter meals.
- `modules/accounts.py` provides local account authentication and per-account profile, plan-history, and daily-water persistence. Passwords are stored as salted PBKDF2 hashes, not plaintext.
- `modules/perceive.py`
  - `load_datasets()` reads `data/foods.csv` and `data/exercises.csv` with pandas and normalizes dataset fields.
  - `validate_user_profile(data)` converts and checks age, gender, height, weight, activity, goal, budget, diet, equipment, and cheat-day cap. Allergies and dislikes become excluded-item terms.
- `modules/decide.py`
  - `calculate_targets(profile)` calculates BMR with Mifflin-St Jeor, applies the activity factor for TDEE, and adjusts calories for weight loss, muscle gain, or maintenance. It derives protein, fat, and carbohydrate targets.
  - `filter_foods(foods_df, profile)` applies budget and diet rules and excludes matches in food names, allergens, or ingredients.
  - `build_fitplan(profile, foods_df, exercises_df)` selects and scales meals, schedules workouts, builds the grocery totals, and handles the Day 7 plan.
- `modules/act.py`
  - `render_outputs(decision, output_path="my_fitplan.md")` formats the daily summary, grocery list, and seven-day plan for the GUI and saves the Markdown report.

## Safety and planning rules

- If weight is below 45 kg and the selected goal is `weight_loss`, `build_fitplan` returns a blocked result. The UI displays the supportive wellness message; no plan report is saved.
- The Day 7 cap is `floor(min(user cheat-day cap, daily calorie target + 250))`. When an eligible fast-food option exists, Day 7 includes one moderate portion with balanced meals. Options are checked against diet, budget, allergies/dislikes, and a portion-calorie limit; available alternatives are presented as swaps, not additional food. If no option qualifies, Day 7 uses balanced meals without fast food.
- `decide.py` shuffles each filtered main-meal category for every generation and uses distinct choices throughout the week. If a user's budget, diet, and exclusions leave fewer than seven choices for a category, generation reports which filters need adjustment.
- Regular meal selection is derived from profile details and day number. Food filters remain in `decide.py`; UI and output formatting do not duplicate them.

## Local data and output

- `data/foods.csv` supplies food names, categories and meal types, serving sizes, nutrition, cost tiers, diet flags, allergens, and ingredients.
- `data/exercises.csv` supplies exercise names, muscle groups, equipment, difficulty, and estimated calories per 30 minutes.
- The generated `my_fitplan.md` contains the profile summary, calorie and macro targets, consolidated scaled grocery list, daily meals and workouts, and Day 7 choice or alternatives.
- On Windows, account data is stored in `%LOCALAPPDATA%\FitPlan AI\fitplan.sqlite3`; other platforms use `~/.fitplan-ai/fitplan.sqlite3`.
- The water tracker records 250 mL increments against a general 2,000 mL daily reminder. It resets its displayed total on the next local calendar day; this reminder is not personalized medical advice.
