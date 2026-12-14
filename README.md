# FitPlan AI - Smart Diet & Workout Planner

FitPlan AI is a local Tkinter desktop app that creates a personalized 7-day diet and workout plan from profile details and the local CSV datasets. The login screen and planner are both implemented in `ui_tkinter.py`.

## Setup and launch (Windows PowerShell)

Run these commands from the repository root:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python ui_tkinter.py
```

If PowerShell blocks activation, allow scripts for the current terminal only, then activate again:

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
.\.venv\Scripts\Activate.ps1
```

Create an account on first use; new accounts are signed in automatically. On later visits, sign in with the same username and password. Account passwords are stored as salted hashes in a local SQLite database. The latest profile and generated-plan history are saved per account.

## What it does

- Validates the profile, then calculates BMR, TDEE, calorie targets, and macros.
- Builds meals from `data/foods.csv` and workouts from `data/exercises.csv`, applying budget, diet, allergy/dislike, and equipment filters.
- Offers 20+ breakfast, lunch, and dinner choices, including desi and vegetarian meals, and avoids repeating a meal within the same 7-day plan when enough filtered options are available.
- Tracks a general 2 L daily water reminder in 250 mL glasses; hydration progress is saved per user and day.
- Blocks weight-loss planning when weight is below 45 kg and displays a supportive message instead.
- Keeps Day 7 within `min(user calorie cap, daily target + 250 kcal)`. It offers one moderate fast-food portion with balanced meals and eligible alternatives; if none match the user's filters, Day 7 remains balanced without fast food.
- Displays the summary, consolidated grocery list, and seven-day plan, and saves the report as UTF-8 Markdown to `my_fitplan.md`.

See [docs/architecture.md](docs/architecture.md) for the module responsibilities and planning flow.
