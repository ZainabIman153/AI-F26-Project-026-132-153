from pathlib import Path

UNDERWEIGHT_MESSAGE = (
    "A little reminder for your health: since your weight is under 45 kg, "
    "a weight-loss plan is not recommended. Take care of yourself, focus on "
    "nourishing meals and steady energy, and check with a doctor or healthcare "
    "professional if you ever feel unsure. Wishing you good health and all the very best!"
)


def render_outputs(decision: dict, output_path: str = "my_fitplan.md") -> dict:
    if decision.get("blocked_underweight"):
        return {
            "blocked_underweight": True,
            "wellness_message": UNDERWEIGHT_MESSAGE,
            "summary_text": UNDERWEIGHT_MESSAGE,
            "daily_summary": UNDERWEIGHT_MESSAGE,
            "grocery_text": "",
            "plan_markdown": "",
            "plan_text": UNDERWEIGHT_MESSAGE,
            "daily_plan_texts": [],
            "report_markdown": "",
            "saved_path": None,
        }

    profile = decision["profile"]
    macros = decision["macros"]
    day_seven = decision["days"][-1]
    excluded_items = ", ".join(profile["excluded_items"]) or "None"

    summary_lines = [
        "DAILY SUMMARY",
        (
            f"Profile: age {profile['age']} | {profile['gender']} | "
            f"{profile['height_cm']:g} cm | {profile['weight_kg']:g} kg | "
            f"Activity: {profile['activity']}"
        ),
        f"Daily calorie target: {decision['daily_kcal']} kcal",
        f"BMR / TDEE: {decision['bmr']} / {decision['tdee']} kcal",
        (
            f"Day 7 cheat-day cap: {day_seven['day_cap']} kcal "
            f"(user limit: {profile['cheat_cap']} kcal)"
        ),
        (
            f"Macros: Protein {macros['protein_g']} g | "
            f"Carbohydrates {macros['carbs_g']} g | Fat {macros['fat_g']} g"
        ),
        f"Goal: {profile['goal']}",
        f"Budget: {profile['budget']}",
        f"Diet rule: {profile['diet']}",
        f"Excluded items: {excluded_items}",
    ]

    grocery_lines = ["CONSOLIDATED GROCERY LIST"]
    for item in decision["grocery_list"]:
        grocery_lines.append(
            f"- {item['name']} | Serving size: {item['serving_size']} | "
            f"Total scaled servings: {item['total_servings']}"
        )
    if not decision["grocery_list"]:
        grocery_lines.append("- No grocery items.")

    plan_lines = ["## 7-Day Diet & Workout Plan", ""]
    display_plan_lines = ["7-DAY DIET & WORKOUT PLAN", ""]
    daily_plan_texts = []
    for day in decision["days"]:
        day_start = len(display_plan_lines)
        if day["is_cheat_day"]:
            heading = (
                f"Day {day['day']} - Controlled Cheat Day "
                f"(Cap: {day['day_cap']} kcal)"
            )
        else:
            heading = f"Day {day['day']}"

        plan_lines.extend([f"### {heading}", ""])
        display_plan_lines.extend([heading.upper(), ""])
        if day["is_cheat_day"]:
            plan_lines.append(f"- **Daily cap:** {day['day_cap']} kcal")
            display_plan_lines.append(f"Daily cap: {day['day_cap']} kcal")
        if "total_calories" in day:
            target_label = "cap" if day["is_cheat_day"] else "target"
            plan_lines.append(
                f"- **Estimated total:** {day['total_calories']} / "
                f"{day['day_cap']} kcal {target_label}"
            )
            display_plan_lines.append(
                f"Estimated total: {day['total_calories']} / "
                f"{day['day_cap']} kcal {target_label}"
            )
        for meal in day["meals"]:
            is_fast_food = meal.get("is_fast_food", False)
            slot = "Moderate fast-food choice (Lunch)" if is_fast_food else meal["slot"]
            plan_lines.append(
                f"- **{slot}:** {meal['name']} "
                f"({meal['serving_size']}) - scaled serving: x{meal['scale']}; "
                f"approximately {meal['calories']} kcal"
            )
            display_plan_lines.append(
                f"{slot}: {meal['name']} ({meal['serving_size']}) - "
                f"scaled serving x{meal['scale']}; approximately "
                f"{meal['calories']} kcal"
            )
        if day["is_cheat_day"] and day.get("fast_food_alternatives"):
            plan_lines.append(
                "- **Alternative swaps (choose one instead; not additional):**"
            )
            display_plan_lines.append(
                "Alternative swaps (choose one instead; not additional):"
            )
            for option in day["fast_food_alternatives"]:
                plan_lines.append(
                    f"  - {option['name']} ({option['portion']}; "
                    f"{option['calories']} kcal; estimated day total if swapped: "
                    f"{option['estimated_day_total_calories']} / "
                    f"{day['day_cap']} kcal)"
                )
                display_plan_lines.append(
                    f"  - {option['name']} ({option['portion']}; "
                    f"{option['calories']} kcal; estimated day total if swapped: "
                    f"{option['estimated_day_total_calories']} / "
                    f"{day['day_cap']} kcal)"
                )
        elif day["is_cheat_day"] and day.get("fast_food_unavailable"):
            unavailable_message = (
                "No moderate fast-food option matched your diet, budget, "
                "calorie cap, and allergy/dislike filters; this day stays "
                "balanced without a fast-food item."
            )
            plan_lines.append(f"- **Fast-food options:** {unavailable_message}")
            display_plan_lines.append(f"Fast-food options: {unavailable_message}")
        plan_lines.extend([f"- **Workout:** {day['workout']}", ""])
        display_plan_lines.extend([f"Workout: {day['workout']}", ""])
        daily_plan_texts.append(
            "\n".join(display_plan_lines[day_start:]).rstrip()
        )

    daily_summary = "\n".join(summary_lines)
    grocery_text = "\n".join(grocery_lines)
    plan_markdown = "\n".join(plan_lines).rstrip()
    plan_text = "\n".join(display_plan_lines).rstrip()
    summary_markdown = "\n".join(
        [
            (
                f"- **Profile:** age {profile['age']} | {profile['gender']} | "
                f"{profile['height_cm']:g} cm | {profile['weight_kg']:g} kg | "
                f"activity: {profile['activity']}"
            ),
            f"- **Daily calorie target:** {decision['daily_kcal']} kcal",
            f"- **BMR / TDEE:** {decision['bmr']} / {decision['tdee']} kcal",
            (
                f"- **Day 7 cheat-day cap:** {day_seven['day_cap']} kcal "
                f"(user limit: {profile['cheat_cap']} kcal)"
            ),
            (
                f"- **Macros:** Protein {macros['protein_g']} g; "
                f"carbohydrates {macros['carbs_g']} g; fat {macros['fat_g']} g"
            ),
            f"- **Goal:** {profile['goal']}",
            f"- **Budget:** {profile['budget']}",
            f"- **Diet rule:** {profile['diet']}",
            f"- **Excluded items:** {excluded_items}",
        ]
    )
    report_markdown = "\n\n".join(
        [
            "# FitPlan AI - 7-Day Diet & Workout Plan",
            "## Daily Summary\n\n" + summary_markdown,
            "## Consolidated Grocery List\n\n" + "\n".join(grocery_lines[1:]),
            plan_markdown,
        ]
    )

    saved_file = Path(output_path)
    saved_file.write_text(report_markdown + "\n", encoding="utf-8")

    return {
        "blocked_underweight": False,
        "wellness_message": "",
        "summary_text": f"{daily_summary}\n\n{grocery_text}",
        "daily_summary": daily_summary,
        "grocery_text": grocery_text,
        "plan_markdown": plan_markdown,
        "plan_text": plan_text,
        "daily_plan_texts": daily_plan_texts,
        "report_markdown": report_markdown,
        "saved_path": str(saved_file),
    }
