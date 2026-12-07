# FitPlan AI – Smart Diet & Workout Planner

## Team

| Name | Roll Number | GitHub |
|---|---|---|
| Hajra-Asif | 026 | @HajraAsif-026 |
| Abdul-Rehman | 132 | @Abdul-Rehman132 |
| Zainab-Iman | 153 | @Zainabiman153 |

## Idea

**One sentence:** An agent that takes a user's body metrics, fitness goal, dietary rules, and available equipment, calculates nutrition targets, and builds a personalized 7-day diet and workout plan.

**Who uses it and why:** Students and beginners who want to stay fit but struggle with generic online plans that ignore their body stats, local food options, budgets, or available equipment—and who find hiring a trainer expensive or calculating daily calories and macros manually confusing.

## Agent Design

**What it perceives (input):** An interactive CLI prompts the user for age, gender, height, weight, activity level, fitness goal (weight loss, muscle gain, or maintenance), dietary preferences, and available equipment. The agent also reads nutritional values from foods.csv and exercise metadata from exercises.csv.

**How it decides:** It calculates Basal Metabolic Rate (BMR) and Total Daily Energy Expenditure (TDEE) using the Mifflin-St Jeor equation, sets target calories and macros for the chosen goal, and filters out restricted foods or incompatible exercises. If too few options remain, a rule-based fallback relaxes minor constraints while keeping the calorie target intact. It then scores and schedules a balanced 7-day meal and workout plan, optionally adding coaching tips via an LLM when configured (with full offline rule-based execution by default).

**What it does (output / action):** It writes the formatted 7-day diet and workout plan to my_fitplan.md and prints a daily calorie/macro summary along with a consolidated grocery list in the terminal.

### Diagram

```mermaid
flowchart TD
    A(["Start"]) --> B["Perceive: Read CLI profile and CSVs"]
    B --> C["Decide: Compute BMR, TDEE and macros"]
    C --> D{"Enough matching items?"}
    D -- "Yes" --> E["Score and pick meals and workouts"]
    D -- "No" --> F["Relax minor limits; keep calories"]
    F --> E
    E --> G["Build 7-day diet and workout plan"]
    G --> H{"LLM tips enabled?"}
    H -- "Yes" --> I["Add optional coaching tips"]
    H -- "No" --> J["Keep offline rule-based plan"]
    I --> K["Act: Save my_fitplan.md"]
    J --> K
    K --> L["Print summary and grocery list"]
    L --> M(["Done"])
```
