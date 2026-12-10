from pathlib import Path
import pandas as pd

VALID_GENDERS = {"male", "female"}
VALID_ACTIVITIES = {"sedentary", "light", "moderate", "active"}
VALID_GOALS = {"weight_loss", "muscle_gain", "maintenance"}
VALID_BUDGETS = {"low", "medium", "high"}
VALID_DIETS = {"standard", "vegetarian", "no_meat"}
VALID_EQUIPMENT = {"any", "none", "mat", "dumbbells"}

def _parse_bool(val) -> bool:
    if isinstance(val, bool):
        return val
    return str(val).strip().lower() in {"true", "1", "yes"}

def _parse_csv_list(raw_text: str) -> list[str]:
    if not raw_text:
        return []
    cleaned = [item.strip().lower() for item in str(raw_text).split(",")]
    return [item for item in cleaned if item and item != "none"]

def load_datasets(foods_path: str = "data/foods.csv", exercises_path: str = "data/exercises.csv"):
    foods_df = pd.read_csv(Path(foods_path))
    exercises_df = pd.read_csv(Path(exercises_path))
    foods_df["is_vegetarian"] = foods_df["is_vegetarian"].apply(_parse_bool)
    foods_df["contains_meat"] = foods_df["contains_meat"].apply(_parse_bool)
    foods_df["allergens"] = foods_df["allergens"].fillna("none").astype(str).str.lower()
    foods_df["cost_tier"] = foods_df["cost_tier"].astype(str).str.lower().str.strip()
    foods_df["category"] = foods_df["category"].astype(str).str.lower().str.strip()
    if "meal_type" not in foods_df:
        foods_df["meal_type"] = "ingredient"
    if "ingredients" not in foods_df:
        foods_df["ingredients"] = "none"
    foods_df["meal_type"] = foods_df["meal_type"].fillna(
        "ingredient"
    ).astype(str).str.lower().str.strip()
    foods_df["ingredients"] = foods_df["ingredients"].fillna(
        "none"
    ).astype(str).str.lower().str.strip()
    return foods_df, exercises_df

def validate_user_profile(data: dict) -> dict:
    age = int(data["age"])
    gender = str(data["gender"]).strip().lower()
    height_cm = float(data["height_cm"])
    weight_kg = float(data["weight_kg"])
    activity = str(data["activity"]).strip().lower()
    goal = str(data["goal"]).strip().lower()
    budget = str(data["budget"]).strip().lower()
    diet = str(data["diet"]).strip().lower()
    equipment = str(data.get("equipment", "any")).strip().lower()
    cheat_cap = float(data["cheat_cap"])

    if not (10 <= age <= 100):
        raise ValueError("Age must be between 10 and 100.")
    if gender not in VALID_GENDERS:
        raise ValueError("Gender must be male or female.")
    if not (100.0 <= height_cm <= 240.0):
        raise ValueError("Height must be between 100 and 240 cm.")
    if not (20.0 <= weight_kg <= 250.0):
        raise ValueError("Weight must be between 20 and 250 kg.")
    if activity not in VALID_ACTIVITIES:
        raise ValueError("Invalid activity level.")
    if goal not in VALID_GOALS:
        raise ValueError("Invalid goal.")
    if budget not in VALID_BUDGETS:
        raise ValueError("Invalid budget tier.")
    if diet not in VALID_DIETS:
        raise ValueError("Invalid diet option.")
    if equipment not in VALID_EQUIPMENT:
        raise ValueError("Invalid equipment preference.")
    if not (900.0 <= cheat_cap <= 6000.0):
        raise ValueError("Cheat-day calorie cap must be between 900 and 6000.")

    excluded = sorted(set(_parse_csv_list(data.get("allergies", "")) + _parse_csv_list(data.get("dislikes", ""))))
    return {
        "age": age, "gender": gender, "height_cm": height_cm, "weight_kg": weight_kg,
        "activity": activity, "goal": goal, "budget": budget, "diet": diet,
        "equipment": equipment,
        "excluded_items": excluded, "cheat_cap": cheat_cap,
    }
