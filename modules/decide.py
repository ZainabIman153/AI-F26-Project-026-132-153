from collections import Counter
import math
import random
import re

import pandas as pd

ACTIVITY_FACTORS = {"sedentary": 1.2, "light": 1.375, "moderate": 1.55, "active": 1.725}
BUDGET_RANK = {"low": 1, "medium": 2, "high": 3}
FAST_FOOD_OPTIONS = [
    {
        "name": "Small fries",
        "calories": 230,
        "portion": "1 small order (about 75 g)",
        "diet_tags": {"standard", "vegetarian", "no_meat"},
        "allergens": [],
        "ingredients": "potato, vegetable oil, salt",
        "cost_tier": "low",
    },
    {
        "name": "Bean-and-vegetable taco",
        "calories": 210,
        "portion": "1 small taco",
        "diet_tags": {"standard", "vegetarian", "no_meat"},
        "allergens": [],
        "ingredients": "corn tortilla, black beans, lettuce, salsa",
        "cost_tier": "low",
    },
    {
        "name": "Small apple pie",
        "calories": 240,
        "portion": "1 mini pie",
        "diet_tags": {"standard", "vegetarian", "no_meat"},
        "allergens": ["wheat"],
        "ingredients": "wheat pastry, apple, sugar",
        "cost_tier": "low",
    },
    {
        "name": "Small frozen yogurt cup",
        "calories": 190,
        "portion": "1 small cup",
        "diet_tags": {"standard", "vegetarian", "no_meat"},
        "allergens": ["milk"],
        "ingredients": "milk, yogurt, fruit",
        "cost_tier": "low",
    },
    {
        "name": "Grilled corn cup",
        "calories": 170,
        "portion": "1 small cup",
        "diet_tags": {"standard", "vegetarian", "no_meat"},
        "allergens": [],
        "ingredients": "sweet corn, lime, herbs",
        "cost_tier": "low",
    },
    {
        "name": "Small fruit cup",
        "calories": 100,
        "portion": "1 small cup",
        "diet_tags": {"standard", "vegetarian", "no_meat"},
        "allergens": [],
        "ingredients": "apple, grapes, melon",
        "cost_tier": "low",
    },
    {
        "name": "Small side salad",
        "calories": 140,
        "portion": "1 small side bowl",
        "diet_tags": {"standard", "vegetarian", "no_meat"},
        "allergens": [],
        "ingredients": "lettuce, tomato, cucumber, lemon",
        "cost_tier": "low",
    },
    {
        "name": "Single slice cheese pizza",
        "calories": 285,
        "portion": "1 standard slice",
        "diet_tags": {"standard", "vegetarian", "no_meat"},
        "allergens": ["wheat", "milk"],
        "ingredients": "wheat crust, tomato, mozzarella cheese",
        "cost_tier": "medium",
    },
    {
        "name": "Small falafel pita",
        "calories": 290,
        "portion": "1 small pita",
        "diet_tags": {"standard", "vegetarian", "no_meat"},
        "allergens": ["wheat", "sesame"],
        "ingredients": "chickpeas, wheat pita, sesame tahini, vegetables",
        "cost_tier": "medium",
    },
    {
        "name": "Small chicken wrap",
        "calories": 300,
        "portion": "1 small wrap",
        "diet_tags": {"standard"},
        "allergens": ["wheat", "milk"],
        "ingredients": "chicken, wheat tortilla, yogurt sauce",
        "cost_tier": "medium",
    },
    {
        "name": "Four-piece chicken nuggets",
        "calories": 280,
        "portion": "4 small pieces",
        "diet_tags": {"standard"},
        "allergens": ["wheat", "soy"],
        "ingredients": "chicken, wheat coating, soy oil",
        "cost_tier": "medium",
    },
    {
        "name": "Mini grilled chicken sandwich",
        "calories": 300,
        "portion": "1 mini sandwich",
        "diet_tags": {"standard"},
        "allergens": ["wheat", "sesame"],
        "ingredients": "chicken, wheat bun, sesame",
        "cost_tier": "medium",
    },
    {
        "name": "Small chocolate chip cookie",
        "calories": 220,
        "portion": "1 small cookie",
        "diet_tags": {"standard", "vegetarian", "no_meat"},
        "allergens": ["wheat", "milk", "soy"],
        "ingredients": "wheat flour, chocolate, milk, soy lecithin",
        "cost_tier": "low",
    },
]

def calculate_targets(profile: dict) -> tuple[float, float, int]:
    base_bmr = (10.0 * profile["weight_kg"]) + (6.25 * profile["height_cm"]) - (5.0 * profile["age"])
    bmr = base_bmr + 5.0 if profile["gender"] == "male" else base_bmr - 161.0
    tdee = bmr * ACTIVITY_FACTORS[profile["activity"]]
    if profile["goal"] == "weight_loss":
        target_kcal = max(1200.0, tdee - 400.0)
    elif profile["goal"] == "muscle_gain":
        target_kcal = tdee + 300.0
    else:
        target_kcal = tdee
    return round(bmr, 1), round(tdee, 1), int(round(target_kcal))


def _contains_excluded_item(text: str, excluded_items: list[str]) -> bool:
    tokens = re.findall(r"[a-z0-9]+", str(text).lower())
    for excluded in excluded_items:
        excluded_tokens = re.findall(r"[a-z0-9]+", excluded.lower())
        if not excluded_tokens:
            continue
        token_count = len(excluded_tokens)
        if any(
            tokens[index:index + token_count] == excluded_tokens
            for index in range(len(tokens) - token_count + 1)
        ):
            return True
    return False


def filter_foods(foods_df: pd.DataFrame, profile: dict) -> pd.DataFrame:
    df = foods_df.copy()
    max_rank = BUDGET_RANK[profile["budget"]]
    df = df[df["cost_tier"].map(lambda t: BUDGET_RANK.get(t, 99) <= max_rank)]

    if profile["diet"] == "vegetarian":
        df = df[df["is_vegetarian"] & (~df["contains_meat"])]
    elif profile["diet"] == "no_meat":
        df = df[~df["contains_meat"]]

    excluded = profile["excluded_items"]
    if excluded:
        df = df[
            df.apply(
                lambda row: not _contains_excluded_item(
                    " ".join(
                        (
                            str(row.get("name", "")),
                            str(row.get("allergens", "")),
                            str(row.get("ingredients", "")),
                        )
                    ),
                    excluded,
                ),
                axis=1,
            )
        ]

    if df.empty:
        raise ValueError("No foods match your selected budget, diet, and allergy/dislike filters.")
    return df.reset_index(drop=True)


def _eligible_fast_foods(profile: dict, day_cap: int) -> list[dict]:
    max_portion_calories = min(300, day_cap // 3)
    max_budget_rank = BUDGET_RANK[profile["budget"]]
    excluded = profile["excluded_items"]
    eligible = []

    for option in FAST_FOOD_OPTIONS:
        searchable_text = " ".join(
            [
                option["name"],
                option["ingredients"],
                *option["allergens"],
            ]
        ).lower()
        if profile["diet"] not in option["diet_tags"]:
            continue
        if BUDGET_RANK[option["cost_tier"]] > max_budget_rank:
            continue
        if option["calories"] > max_portion_calories:
            continue
        if _contains_excluded_item(searchable_text, excluded):
            continue
        eligible.append(option)

    return eligible


def _build_meal_schedule(
    food_rows: list[dict],
    meal_types: tuple[str, ...],
) -> dict[str, list[dict]]:
    schedule = {}
    for meal_type in meal_types:
        options = sorted(
            (
                item
                for item in food_rows
                if str(item.get("category", item.get("meal_type", ""))).strip().lower() == meal_type
            ),
            key=lambda item: item["name"],
        )
        if not options:
            raise ValueError(
                f"No {meal_type} options match your filters. Adjust your "
                "budget, diet, or allergies/dislikes."
            )
        random.shuffle(options)
        schedule[meal_type] = [
            options[index % len(options)]
            for index in range(7)
        ]
    return schedule


def _allocate_calories(total_calories: int, proportions: tuple[float, ...]) -> list[int]:
    allocations = [
        int(round(total_calories * proportion))
        for proportion in proportions[:-1]
    ]
    allocations.append(total_calories - sum(allocations))
    return allocations


def _scaled_meal(
    item: dict,
    slot: str,
    target_calories: int,
    grocery_counts: Counter,
) -> dict:
    base_calories = max(40.0, float(item["calories"]))
    scale = round(target_calories / base_calories, 3)
    grocery_counts[(item["name"], item["serving_size"])] += scale
    return {
        "slot": slot,
        "name": item["name"],
        "serving_size": item["serving_size"],
        "scale": scale,
        "calories": int(round(base_calories * scale)),
    }


def _select_day_meals(
    meal_schedule: dict[str, list[dict]],
    day_idx: int,
    meal_types: tuple[str, ...],
) -> list[dict]:
    return [
        meal_schedule[meal_type][day_idx - 1]
        for meal_type in meal_types
    ]


def _build_cheat_day(
    profile: dict,
    meal_schedule: dict[str, list[dict]],
    day_cap: int,
    grocery_counts: Counter,
) -> dict:
    eligible_fast_foods = _eligible_fast_foods(profile, day_cap)
    suggestions = random.sample(
        eligible_fast_foods, min(4, len(eligible_fast_foods))
    )
    fast_food_choice = suggestions[0] if suggestions else None
    fast_food_alternatives = suggestions[1:]
    reserved_fast_food_calories = max(
        (option["calories"] for option in suggestions),
        default=0,
    )

    if fast_food_choice:
        balanced_foods = _select_day_meals(
            meal_schedule,
            7,
            ("breakfast", "dinner"),
        )
        balanced_budget = day_cap - reserved_fast_food_calories
        breakfast_target, dinner_target = _allocate_calories(
            balanced_budget,
            (0.45, 0.55),
        )
        meals = [
            _scaled_meal(
                balanced_foods[0],
                "Breakfast",
                breakfast_target,
                grocery_counts,
            ),
            _scaled_meal(
                balanced_foods[1],
                "Dinner",
                dinner_target,
                grocery_counts,
            ),
        ]
        choice_meal = {
            "slot": "Lunch (moderate fast-food portion)",
            "name": fast_food_choice["name"],
            "serving_size": fast_food_choice["portion"],
            "scale": 1.0,
            "calories": fast_food_choice["calories"],
            "is_fast_food": True,
        }
        meals.insert(1, choice_meal)
        balanced_calories = sum(meal["calories"] for meal in meals if not meal.get("is_fast_food"))
        fast_food_choice = {
            **fast_food_choice,
            "estimated_day_total_calories": (
                balanced_calories + fast_food_choice["calories"]
            ),
        }
        fast_food_alternatives = [
            {
                **option,
                "estimated_day_total_calories": (
                    balanced_calories + option["calories"]
                ),
            }
            for option in fast_food_alternatives
        ]
    else:
        meal_types = ("breakfast", "lunch", "dinner")
        selected = _select_day_meals(meal_schedule, 7, meal_types)
        targets = _allocate_calories(day_cap, (0.25, 0.35, 0.40))
        meals = [
            _scaled_meal(item, slot.title(), target, grocery_counts)
            for item, slot, target in zip(selected, meal_types, targets)
        ]

    total_calories = sum(meal["calories"] for meal in meals)
    return {
        "day": 7,
        "is_cheat_day": True,
        "day_cap": day_cap,
        "total_calories": total_calories,
        "meals": meals,
        "fast_food_choice": fast_food_choice,
        "fast_food_alternatives": fast_food_alternatives,
        "fast_food_unavailable": not bool(fast_food_choice),
        "workout": "",
    }


def build_fitplan(profile: dict, foods_df: pd.DataFrame, exercises_df: pd.DataFrame) -> dict:
    if profile["weight_kg"] < 45.0 and profile["goal"] == "weight_loss":
        return {"blocked_underweight": True, "profile": profile}

    bmr, tdee, daily_kcal = calculate_targets(profile)
    eligible = filter_foods(foods_df, profile)
    food_rows = eligible.to_dict(orient="records")
    meal_schedule = _build_meal_schedule(
        food_rows, ("breakfast", "lunch", "dinner")
    )
    if exercises_df.empty:
        ex_rows = [{"name": "Brisk Walking", "calories_per_30min": 140}]
    else:
        selected_equipment = profile.get("equipment", "any")
        eligible_exercises = exercises_df
        if selected_equipment != "any":
            equipment = exercises_df["equipment"].astype(str).str.strip().str.lower()
            compatible = equipment.eq("none")
            if selected_equipment != "none":
                compatible = compatible | equipment.eq(selected_equipment)
            eligible_exercises = exercises_df[compatible]
            if eligible_exercises.empty:
                raise ValueError(
                    "No exercises match your selected equipment preference."
                )
        ex_rows = eligible_exercises.to_dict(orient="records")

    protein_g = int(round(profile["weight_kg"] * (1.6 if profile["goal"] == "muscle_gain" else 1.2)))
    fat_g = int(round((daily_kcal * 0.25) / 9.0))
    carbs_g = max(50, int(round((daily_kcal - (protein_g * 4) - (fat_g * 9)) / 4.0)))

    grocery_counts = Counter()
    days = []
    for day_idx in range(1, 8):
        is_cheat = (day_idx == 7)
        day_cap = (
            math.floor(min(profile["cheat_cap"], daily_kcal + 250))
            if is_cheat
            else daily_kcal
        )
        if is_cheat:
            day = _build_cheat_day(
                profile,
                meal_schedule,
                day_cap,
                grocery_counts,
            )
            ex = ex_rows[(day_idx - 1) % len(ex_rows)]
            day["workout"] = (
                f"{ex['name']} (30 min, ~{ex['calories_per_30min']} kcal)"
            )
            days.append(day)
            continue

        meal_types = ("breakfast", "lunch", "dinner")
        selected = _select_day_meals(meal_schedule, day_idx, meal_types)
        targets = _allocate_calories(
            daily_kcal,
            (0.25, 0.35, 0.40),
        )
        meals = [
            _scaled_meal(item, slot.title(), target, grocery_counts)
            for item, slot, target in zip(selected, meal_types, targets)
        ]

        ex = ex_rows[(day_idx - 1) % len(ex_rows)]
        days.append(
            {
                "day": day_idx,
                "is_cheat_day": is_cheat,
                "day_cap": day_cap,
                "total_calories": sum(meal["calories"] for meal in meals),
                "meals": meals,
                "workout": (
                    f"{ex['name']} (30 min, ~"
                    f"{ex['calories_per_30min']} kcal)"
                ),
            }
        )

    grocery_list = [{"name": n, "serving_size": s, "total_servings": round(q, 1)} for (n, s), q in sorted(grocery_counts.items())]
    return {
        "blocked_underweight": False, "profile": profile, "bmr": bmr, "tdee": tdee,
        "daily_kcal": daily_kcal, "macros": {"protein_g": protein_g, "carbs_g": carbs_g, "fat_g": fat_g},
        "days": days, "grocery_list": grocery_list,
    }
