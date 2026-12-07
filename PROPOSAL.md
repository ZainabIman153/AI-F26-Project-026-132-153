# FitPlan AI – Smart Diet & Workout Planner

## Team

| Name | Roll Number | GitHub |
| --- | --- | --- |
| Hajra-Asif | 026 | @HajraAsif-026 |
| Abdul-Rehman | 132 | @Abdul-Rehman132 |
| Zainab-Iman | 153 | @Zainabiman153 |

## Idea

**One sentence:** A local Python agent that takes a user's body metrics, fitness goal, dietary rules, allergies/dislikes, budget level, food preferences, and available equipment, calculates daily nutrition targets, and creates a practical, budget-friendly 7-day diet and workout plan.

**Who uses it and why:** Students, middle-class families, and beginners who want to stay fit without overspending or following rigid plans that ignore their budget, food choices, allergies, or equipment. Hiring a trainer is costly, and manually balancing calories, variety, serving sizes, and meal costs is confusing.

## Agent Design

**What it perceives (input):** A command-line interface (CLI) collects and validates the user's age, gender, height, weight, activity level, fitness goal (weight loss, muscle gain, or maintenance), dietary rules (such as vegetarian or no-meat preferences), allergies or disliked items, budget level (`low`, `medium`, or `high`), preferred food items, cheat-day calorie cap, and available equipment. It also reads food nutrition, serving size, cost, and category data from `foods.csv` and exercise details from `exercises.csv`.

**How it decides:** First, a safety rule checks if a user weighing under 45 kg selects weight loss; if so, the agent blocks weight-loss planning and prepares a warm, supportive wellness message instead. Otherwise, it calculates Basal Metabolic Rate (BMR) and Total Daily Energy Expenditure (TDEE) using the Mifflin-St Jeor equation, sets base calorie and macro targets, and applies a slightly higher calorie allowance on one designated cheat day while staying within the user's allowed maximum calories. It strictly excludes allergens/disliked items and filters foods by dietary rules and budget, scales serving sizes reasonably to match targets, ensures essential health categories (such as vegetables and key protein sources) are included, avoids repeating the same item excessively, and uses a fallback rule to relax minor limits (while never re-introducing allergens or violating safety/calorie caps). Finally, it scores and schedules a 7-day diet and workout plan, with optional LLM coaching tips when configured and full offline execution by default.

**What it does (output / action):** For eligible users, the agent saves the complete 7-day diet and workout plan (including scaled servings and the controlled cheat day) to `my_fitplan.md` and prints a daily calorie/macro summary, cost overview, and scaled grocery list in the terminal. If a user under 45 kg requests weight loss, it prints a caring health advice message with best wishes instead of generating a weight-loss plan.

### Diagram

```mermaid
flowchart TD
    A(["Start"]) --> B["Perceive: Validate CLI profile, allergies, budget and CSVs"]
    B --> S{"Weight below 45 kg and goal is weight loss?"}
    S -- "Yes" --> W["Act: Print caring health advice and best wishes"]
    W --> M(["Done"])
    S -- "No" --> C["Decide: Compute BMR, TDEE, macros and cheat-day cap"]
    C --> D{"Enough matching items?"}
    D -- "Yes" --> E["Filter diet/budget/allergies, scale servings, add essentials"]
    D -- "No" --> F["Relax minor limits; keep safety, allergies and caps"]
    F --> E
    E --> G["Schedule 7-day plan avoiding repeats with cheat day"]
    G --> H{"LLM tips enabled?"}
    H -- "Yes" --> I["Add optional coaching tips"]
    H -- "No" --> J["Keep offline rule-based plan"]
    I --> K["Act: Save my_fitplan.md"]
    J --> K
    K --> L["Print summary, cost note and grocery list"]
    L --> M
```

## Tools and Libraries

| Need | What we will use |
| --- | --- |
| Validated CLI input and CSV handling | Python standard library (`csv`, `argparse`/`input`), `pandas`, `numpy` |
| Safety, serving scaling, variety and schedule logic | Python functions, `pandas`, `numpy` (under-45 kg check, Mifflin-St Jeor BMR/TDEE, allergy/budget filters, serving scaling, cheat-day cap) |
| Optional coaching tips | Optional LLM via OpenRouter (`requests`, `python-dotenv`) with an offline rule-based fallback |
| Output and local datasets | Markdown report (`my_fitplan.md`), terminal summary/grocery list, `foods.csv`, `exercises.csv` |

**How to run it:**

```bash
pip install -r requirements.txt
python main.py
```

## Constraints Check

- [x] Runs from a Python script on a local computer
- [x] Does not use n8n, Zapier, GitHub Actions, or a hosting service
- [x] Setup steps are documented in `README.md`, `requirements.txt` is included, and `.env` is in `.gitignore` with `.env.example` provided
- [x] No API keys or private contact details (phone numbers, emails, personal data) are committed
- [x] Can be demonstrated working in about five minutes using local CSV datasets before December 24

## Plan

| Milestone | Goal | Owner |
| --- | --- | --- |
| 1 | Merge `PROPOSAL.md` into `main` by Dec 8 and submit via email | Zainab-Iman (153) & Everyone |
| 2 | Build Perceive module (validated CLI inputs, allergies/cheat cap + `foods.csv` and `exercises.csv`) | Hajra-Asif (026) |
| 3 | Build Decide module (under-45 kg check, BMR/TDEE, allergy/diet/budget rules, serving scaling, cheat-day cap, 7-day schedule) | Abdul-Rehman (132) |
| 4 | Build Act module (`my_fitplan.md`, caring wellness message, terminal summary/scaled grocery list, `.env.example`) | Zainab-Iman (153) |
| 5 | Complete `README.md`, `requirements.txt`, fresh clone test, and 5-minute demo before Dec 24 | Everyone |

## Risks

| What could go wrong | What we will do about it |
| --- | --- |
| Unsafe weight-loss request from an underweight user (below 45 kg) | Block weight-loss plan generation and display a supportive health message with best wishes |
| Allergens, diet, budget, variety, or equipment rules leave too few options | Strictly block allergens/safety violations and relax only minor non-safety limits via fallback |
| Invalid CLI inputs or unrealistic serving totals break the plan | Validate user inputs on entry and cap/scale food servings within realistic daily ranges |
| Cheat day exceeds allowed calories or overuses one item | Enforce the user's cheat-day calorie limit and penalize repeated food items during scheduling |
| API key leaks or no internet connection during the class demo | Store keys in `.env` (listed in `.gitignore`), provide `.env.example`, and keep full offline functionality |
| Scope creep or merge conflicts delay completion before Dec 24 | Keep the core offline planner scoped tightly, follow sequential PR merges (`026` -> `132` -> `153`), and pull `origin/main` before editing |
