import tempfile
import unittest
from pathlib import Path

from modules.act import render_outputs
from modules.decide import _build_meal_schedule, build_fitplan
from modules.perceive import load_datasets, validate_user_profile


class PlanVarietyTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.foods, cls.exercises = load_datasets()
        cls.profile_input = {
            "age": "25",
            "gender": "female",
            "height_cm": "165",
            "weight_kg": "62",
            "activity": "moderate",
            "goal": "maintenance",
            "budget": "low",
            "diet": "vegetarian",
            "allergies": "",
            "dislikes": "",
            "equipment": "any",
            "cheat_cap": "2200",
        }

    def test_catalog_has_twenty_unique_main_meals_per_category(self):
        meals = self.foods[self.foods["meal_type"].isin(
            ("breakfast", "lunch", "dinner")
        )]
        counts = meals.groupby("meal_type")["name"].nunique()

        for meal_type in ("breakfast", "lunch", "dinner"):
            with self.subTest(meal_type=meal_type):
                self.assertGreaterEqual(counts[meal_type], 20)

    def test_catalog_has_affordable_vegetarian_options_without_peanuts(self):
        categorized_meals = self.foods[
            self.foods["meal_type"].isin(
                ("breakfast", "lunch", "dinner", "snack")
            )
        ]
        self.assertTrue(
            (categorized_meals["category"] == categorized_meals["meal_type"]).all()
        )
        matching = self.foods[
            (self.foods["cost_tier"] == "low")
            & self.foods["is_vegetarian"]
            & ~self.foods["contains_meat"]
            & ~self.foods.apply(
                lambda row: "peanut" in " ".join(
                    (
                        str(row["name"]),
                        str(row["allergens"]),
                        str(row["ingredients"]),
                    )
                ).lower(),
                axis=1,
            )
        ]

        for meal_type in ("breakfast", "lunch", "dinner", "snack"):
            with self.subTest(meal_type=meal_type):
                options = matching[matching["meal_type"] == meal_type]
                self.assertGreaterEqual(options["name"].nunique(), 10)

    def test_short_categories_rotate_and_empty_categories_fail_clearly(self):
        foods = [
            {"name": "First", "meal_type": "breakfast"},
            {"name": "Second", "meal_type": "breakfast"},
        ]

        schedule = _build_meal_schedule(foods, ("breakfast",))

        self.assertEqual(len(schedule["breakfast"]), 7)
        self.assertEqual(
            {meal["name"] for meal in schedule["breakfast"]},
            {"First", "Second"},
        )
        with self.assertRaisesRegex(ValueError, "No lunch options"):
            _build_meal_schedule(foods, ("lunch",))

    def test_week_has_unique_meals_and_interactive_day_sections(self):
        input_with_peanut_exclusion = dict(self.profile_input, allergies="peanut")
        profile = validate_user_profile(input_with_peanut_exclusion)
        decision = build_fitplan(profile, self.foods, self.exercises)

        for slot in ("Breakfast", "Lunch", "Dinner"):
            names = [
                next(
                    meal["name"]
                    for meal in day["meals"]
                    if meal["slot"].lower().startswith(slot.lower())
                )
                for day in decision["days"]
            ]
            with self.subTest(slot=slot):
                self.assertEqual(len(names), 7)
                self.assertEqual(len(set(names)), 7)

        with tempfile.TemporaryDirectory() as temp_dir:
            output_path = Path(temp_dir) / "plan.md"
            rendered = render_outputs(decision, str(output_path))
            self.assertTrue(output_path.exists())

        self.assertEqual(len(rendered["daily_plan_texts"]), 7)
        self.assertTrue(all("Workout:" in text for text in rendered["daily_plan_texts"]))

    def test_underweight_safety_block_still_creates_no_report(self):
        raw_profile = dict(self.profile_input, weight_kg="44", goal="weight_loss")
        profile = validate_user_profile(raw_profile)
        decision = build_fitplan(profile, self.foods, self.exercises)

        with tempfile.TemporaryDirectory() as temp_dir:
            output_path = Path(temp_dir) / "blocked.md"
            rendered = render_outputs(decision, str(output_path))

        self.assertTrue(rendered["blocked_underweight"])
        self.assertEqual(rendered["daily_plan_texts"], [])
        self.assertIsNone(rendered["saved_path"])
        self.assertFalse(output_path.exists())


if __name__ == "__main__":
    unittest.main()
