import hashlib
import hmac
import json
import os
import secrets
import sqlite3
from contextlib import contextmanager
from datetime import date, datetime, timezone
from pathlib import Path


PASSWORD_HASH_ITERATIONS = 310_000


class AccountExistsError(ValueError):
    pass


def _default_database_path() -> Path:
    local_app_data = os.environ.get("LOCALAPPDATA")
    if local_app_data:
        return Path(local_app_data) / "FitPlan AI" / "fitplan.sqlite3"
    return Path.home() / ".fitplan-ai" / "fitplan.sqlite3"


class AccountStore:
    def __init__(self, database_path=None):
        self.database_path = Path(database_path or _default_database_path())
        self.database_path.parent.mkdir(parents=True, exist_ok=True)
        self._initialize()

    @contextmanager
    def _connect(self):
        connection = sqlite3.connect(self.database_path)
        try:
            connection.row_factory = sqlite3.Row
            connection.execute("PRAGMA foreign_keys = ON")
            with connection:
                yield connection
        finally:
            connection.close()

    def _initialize(self):
        with self._connect() as connection:
            connection.executescript(
                """
                CREATE TABLE IF NOT EXISTS accounts (
                    user_id INTEGER PRIMARY KEY,
                    username TEXT NOT NULL UNIQUE,
                    display_name TEXT NOT NULL,
                    password_salt BLOB NOT NULL,
                    password_hash BLOB NOT NULL,
                    created_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS profiles (
                    user_id INTEGER PRIMARY KEY
                        REFERENCES accounts(user_id) ON DELETE CASCADE,
                    profile_json TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS plan_history (
                    plan_id INTEGER PRIMARY KEY,
                    user_id INTEGER NOT NULL
                        REFERENCES accounts(user_id) ON DELETE CASCADE,
                    profile_json TEXT NOT NULL,
                    daily_summary TEXT NOT NULL,
                    grocery_text TEXT NOT NULL,
                    plan_text TEXT NOT NULL,
                    created_at TEXT NOT NULL
                );
                CREATE INDEX IF NOT EXISTS plan_history_user_id
                    ON plan_history(user_id, plan_id DESC);
                CREATE TABLE IF NOT EXISTS water_intake (
                    user_id INTEGER NOT NULL
                        REFERENCES accounts(user_id) ON DELETE CASCADE,
                    local_day TEXT NOT NULL,
                    amount_ml INTEGER NOT NULL DEFAULT 0 CHECK(amount_ml >= 0),
                    updated_at TEXT NOT NULL,
                    PRIMARY KEY(user_id, local_day)
                );
                """
            )

    @staticmethod
    def _normalize_username(username):
        return str(username).strip().casefold()

    @staticmethod
    def _hash_password(password, salt):
        return hashlib.pbkdf2_hmac(
            "sha256",
            password.encode("utf-8"),
            salt,
            PASSWORD_HASH_ITERATIONS,
        )

    @staticmethod
    def _account_from_row(row):
        return {
            "user_id": row["user_id"],
            "username": row["username"],
            "display_name": row["display_name"],
        }

    @staticmethod
    def _timestamp():
        return datetime.now(timezone.utc).isoformat(timespec="seconds")

    def create_account(self, username, display_name, password):
        normalized_username = self._normalize_username(username)
        display_name = str(display_name).strip()
        if not normalized_username or not display_name or not password:
            raise ValueError("Name, username, and password are required.")

        salt = secrets.token_bytes(16)
        password_hash = self._hash_password(password, salt)
        try:
            with self._connect() as connection:
                cursor = connection.execute(
                    """
                    INSERT INTO accounts (
                        username, display_name, password_salt,
                        password_hash, created_at
                    ) VALUES (?, ?, ?, ?, ?)
                    """,
                    (
                        normalized_username,
                        display_name,
                        salt,
                        password_hash,
                        self._timestamp(),
                    ),
                )
                user_id = cursor.lastrowid
        except sqlite3.IntegrityError as exc:
            raise AccountExistsError(
                "An account already exists for that username."
            ) from exc

        return {
            "user_id": user_id,
            "username": normalized_username,
            "display_name": display_name,
        }

    def authenticate(self, username, password):
        normalized_username = self._normalize_username(username)
        if not normalized_username or not password:
            return None

        with self._connect() as connection:
            row = connection.execute(
                """
                SELECT user_id, username, display_name,
                       password_salt, password_hash
                FROM accounts
                WHERE username = ?
                """,
                (normalized_username,),
            ).fetchone()

        if row is None:
            return None

        candidate_hash = self._hash_password(password, row["password_salt"])
        if not hmac.compare_digest(candidate_hash, row["password_hash"]):
            return None
        return self._account_from_row(row)

    def save_profile(self, user_id, profile):
        if not isinstance(profile, dict):
            raise ValueError("Profile data must be a mapping.")
        profile_json = json.dumps(profile, ensure_ascii=False, sort_keys=True)
        with self._connect() as connection:
            connection.execute(
                """
                INSERT INTO profiles (user_id, profile_json, updated_at)
                VALUES (?, ?, ?)
                ON CONFLICT(user_id) DO UPDATE SET
                    profile_json = excluded.profile_json,
                    updated_at = excluded.updated_at
                """,
                (user_id, profile_json, self._timestamp()),
            )

    def load_profile(self, user_id):
        with self._connect() as connection:
            row = connection.execute(
                "SELECT profile_json FROM profiles WHERE user_id = ?",
                (user_id,),
            ).fetchone()
        if row is None:
            return None
        return json.loads(row["profile_json"])

    def save_plan_history(self, user_id, profile, outputs):
        if outputs.get("blocked_underweight"):
            raise ValueError("A blocked plan cannot be saved to plan history.")
        profile_json = json.dumps(profile, ensure_ascii=False, sort_keys=True)
        with self._connect() as connection:
            cursor = connection.execute(
                """
                INSERT INTO plan_history (
                    user_id, profile_json, daily_summary, grocery_text,
                    plan_text, created_at
                ) VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    user_id,
                    profile_json,
                    outputs["daily_summary"],
                    outputs["grocery_text"],
                    outputs["plan_text"],
                    self._timestamp(),
                ),
            )
            return cursor.lastrowid

    def list_plan_history(self, user_id):
        with self._connect() as connection:
            rows = connection.execute(
                """
                SELECT plan_id, created_at
                FROM plan_history
                WHERE user_id = ?
                ORDER BY plan_id DESC
                """,
                (user_id,),
            ).fetchall()
        return [dict(row) for row in rows]

    def get_plan_history(self, user_id, plan_id):
        with self._connect() as connection:
            row = connection.execute(
                """
                SELECT profile_json, daily_summary, grocery_text, plan_text,
                       created_at
                FROM plan_history
                WHERE user_id = ? AND plan_id = ?
                """,
                (user_id, plan_id),
            ).fetchone()
        if row is None:
            return None
        record = dict(row)
        record["profile"] = json.loads(record.pop("profile_json"))
        return record

    @staticmethod
    def _local_day(day):
        day = date.today() if day is None else day
        if isinstance(day, date):
            return day.isoformat()
        return date.fromisoformat(str(day)).isoformat()

    def get_water_intake(self, user_id, day=None):
        local_day = self._local_day(day)
        with self._connect() as connection:
            row = connection.execute(
                """
                SELECT amount_ml FROM water_intake
                WHERE user_id = ? AND local_day = ?
                """,
                (user_id, local_day),
            ).fetchone()
        return 0 if row is None else row["amount_ml"]

    def adjust_water_intake(self, user_id, delta_ml, day=None):
        if (
            not isinstance(delta_ml, int)
            or isinstance(delta_ml, bool)
            or not delta_ml
        ):
            raise ValueError("Water intake adjustment must be a non-zero integer.")
        local_day = self._local_day(day)
        with self._connect() as connection:
            connection.execute(
                """
                INSERT OR IGNORE INTO water_intake (
                    user_id, local_day, amount_ml, updated_at
                ) VALUES (?, ?, 0, ?)
                """,
                (user_id, local_day, self._timestamp()),
            )
            connection.execute(
                """
                UPDATE water_intake
                SET amount_ml = MAX(0, amount_ml + ?), updated_at = ?
                WHERE user_id = ? AND local_day = ?
                """,
                (delta_ml, self._timestamp(), user_id, local_day),
            )
        return self.get_water_intake(user_id, local_day)
