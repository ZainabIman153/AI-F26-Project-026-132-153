import sqlite3
import tempfile
import unittest
from pathlib import Path

from modules.accounts import AccountExistsError, AccountStore


class AccountStoreTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        database_path = Path(self.temp_dir.name) / "fitplan.sqlite3"
        self.store = AccountStore(database_path)

    def tearDown(self):
        self.temp_dir.cleanup()

    def test_account_creation_authenticates_without_storing_plaintext_password(self):
        account = self.store.create_account("Alex", "Alex Smith", "private-pass")

        self.assertEqual(
            self.store.authenticate(" alex ", "private-pass"),
            account,
        )
        self.assertIsNone(self.store.authenticate("alex", "wrong-pass"))
        connection = sqlite3.connect(self.store.database_path)
        try:
            password_salt, password_hash = connection.execute(
                "SELECT password_salt, password_hash FROM accounts"
            ).fetchone()
        finally:
            connection.close()
        self.assertNotEqual(password_hash, b"private-pass")
        self.assertEqual(len(password_salt), 16)

    def test_duplicate_usernames_are_case_insensitive(self):
        self.store.create_account("Alex", "Alex Smith", "private-pass")

        with self.assertRaises(AccountExistsError):
            self.store.create_account("ALEX", "Another Alex", "another-pass")

    def test_profiles_and_plan_history_are_scoped_to_the_account(self):
        first_user = self.store.create_account("first", "First User", "password")
        second_user = self.store.create_account("second", "Second User", "password")
        profile = {"age": 25, "goal": "maintenance"}
        outputs = {
            "blocked_underweight": False,
            "daily_summary": "Daily summary",
            "grocery_text": "Grocery list",
            "plan_text": "Seven-day plan",
        }

        self.store.save_profile(first_user["user_id"], profile)
        plan_id = self.store.save_plan_history(
            first_user["user_id"], profile, outputs
        )

        self.assertEqual(self.store.load_profile(first_user["user_id"]), profile)
        self.assertIsNone(self.store.load_profile(second_user["user_id"]))
        record = self.store.get_plan_history(first_user["user_id"], plan_id)
        self.assertEqual(
            {
                key: record[key]
                for key in (
                    "daily_summary",
                    "grocery_text",
                    "plan_text",
                    "profile",
                )
            },
            {
                "daily_summary": "Daily summary",
                "grocery_text": "Grocery list",
                "plan_text": "Seven-day plan",
                "profile": profile,
            },
        )
        self.assertTrue(record["created_at"])
        self.assertIsNone(
            self.store.get_plan_history(second_user["user_id"], plan_id)
        )

    def test_blocked_plan_cannot_be_added_to_history(self):
        account = self.store.create_account("alex", "Alex", "password")

        with self.assertRaises(ValueError):
            self.store.save_plan_history(
                account["user_id"],
                {"weight_kg": 44},
                {"blocked_underweight": True},
            )
        self.assertEqual(self.store.list_plan_history(account["user_id"]), [])

    def test_water_intake_is_persistent_per_user_and_day(self):
        account = self.store.create_account("wateruser", "Water User", "password")
        another_account = self.store.create_account(
            "anotherwateruser", "Another Water User", "password"
        )
        day_one = "2026-12-10"
        day_two = "2026-12-11"

        self.assertEqual(
            self.store.adjust_water_intake(account["user_id"], 250, day_one),
            250,
        )
        self.assertEqual(
            self.store.adjust_water_intake(account["user_id"], 250, day_one),
            500,
        )
        self.assertEqual(self.store.get_water_intake(account["user_id"], day_two), 0)
        reopened_store = AccountStore(self.store.database_path)
        self.assertEqual(
            reopened_store.get_water_intake(account["user_id"], day_one), 500
        )
        self.assertEqual(
            reopened_store.get_water_intake(another_account["user_id"], day_one),
            0,
        )
        self.assertEqual(
            self.store.adjust_water_intake(account["user_id"], -750, day_one),
            0,
        )

    def test_water_adjustment_must_be_a_nonzero_integer(self):
        account = self.store.create_account("wateruser", "Water User", "password")

        for invalid_delta in (0, 0.5, True):
            with self.subTest(invalid_delta=invalid_delta):
                with self.assertRaises(ValueError):
                    self.store.adjust_water_intake(
                        account["user_id"], invalid_delta
                    )


if __name__ == "__main__":
    unittest.main()
