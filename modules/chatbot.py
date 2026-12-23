from __future__ import annotations

import json
import os
import re
from pathlib import Path
from typing import Any
from urllib import error, request


FAST_MODELS = [
    "openrouter/free",
    "meta-llama/llama-3.3-70b-instruct:free",
    "google/gemma-3-27b-it:free",
    "deepseek/deepseek-chat-v3-0324:free",
]

SYSTEM_PROMPT = """You are FitPlan AI Coach, a fast, practical fitness and nutrition assistant inside FitPlan AI.
Rules:
1. Match the user's language and script automatically (Urdu script اردو, Roman Urdu, or English).
2. Keep replies crisp, direct, actionable, and easy to scan.
3. Use active profile/decision context (goals, calories, macros, diet, equipment) naturally when present.
4. Always provide a clear direct answer in the main message content."""


def _load_env_key() -> str:
    key = (os.getenv("OPENROUTER_API_KEY") or "").strip()
    if key:
        return key

    env_path = Path(".env")
    if env_path.exists():
        try:
            for line in env_path.read_text(encoding="utf-8").splitlines():
                line = line.strip()
                if not line or line.startswith("#") or "=" not in line:
                    continue
                k, v = line.split("=", 1)
                if k.strip() == "OPENROUTER_API_KEY":
                    cleaned = v.strip().strip('"').strip("'")
                    if cleaned:
                        return cleaned
        except Exception:
            pass
    return ""


def _detect_mode(text: str) -> str:
    if re.search(r"[\u0600-\u06FF]", text):
        return "urdu"
    roman_markers = {
        "salam", "assalam", "kya", "kaise", "kese", "batao", "batain", "mujhe",
        "mera", "meri", "karna", "karoon", "karun", "diet", "weight", "loss",
        "gain", "workout", "khana", "pani", "madad", "help", "shukriya", "theek",
    }
    tokens = set(re.findall(r"[a-zA-Z']+", text.lower()))
    if len(tokens & roman_markers) >= 1 and not tokens.issubset({"hi", "hello", "hey", "ok", "okay", "thanks", "thank", "you"}):
        return "roman"
    return "en"


def _instant_reply(text: str) -> str | None:
    cleaned = re.sub(r"[^\w\s\u0600-\u06FF]", "", text.lower()).strip()
    greetings = {
        "hi", "hii", "hiii", "hey", "hello", "salam", "assalam", "assalamualaikum",
        "assalam o alaikum", "slam", "aoa", "yo", "sup",
    }
    if cleaned in greetings:
        mode = _detect_mode(text)
        if mode == "urdu":
            return "وعلیکم السلام! میں FitPlan AI Coach ہوں۔ وزن کم کرنے، پٹھوں کی مضبوطی، ڈائٹ یا ورزش کے بارے میں پوچھیں۔"
        if mode == "roman":
            return "Wa Alaikum Assalam! Main FitPlan AI Coach hoon. Weight loss, muscle gain, diet ya workout ke baray mein poochein."
        return "Hi! I'm FitPlan AI Coach. Ask me about workouts, calories, macros, or meal plans."

    thanks = {"thanks", "thank you", "thx", "shukriya", "meharbani", "شکریہ"}
    if cleaned in thanks:
        mode = _detect_mode(text)
        if mode == "urdu":
            return "خوش آمدید! کوئی اور سوال ہو تو بلا جھجھک پوچھیں۔"
        if mode == "roman":
            return "Koi baat nahi! Agar aur kuch poochna ho to zaroor batayein."
        return "You're welcome! Let me know if you want help with anything else."

    return None


def _extract_content(msg: dict[str, Any], choice: dict[str, Any]) -> str:
    content = msg.get("content")
    if isinstance(content, str) and content.strip():
        return content.strip()
    if isinstance(content, list):
        parts = [
            str(item.get("text", "")).strip()
            for item in content
            if isinstance(item, dict) and item.get("text")
        ]
        joined = "\n".join(p for p in parts if p).strip()
        if joined:
            return joined

    # Fallback to reasoning or text fields if content is empty
    for field in ("reasoning_content", "reasoning"):
        r_val = msg.get(field)
        if isinstance(r_val, str) and r_val.strip():
            return r_val.strip()

    c_text = choice.get("text")
    if isinstance(c_text, str) and c_text.strip():
        return c_text.strip()

    return ""


class FitPlanChatbot:
    """Fast multilingual OpenRouter coach for FitPlan AI."""

    def __init__(
        self,
        decision_context: dict[str, Any] | None = None,
        api_key: str | None = None,
        models: list[str] | None = None,
        max_history: int = 6,
    ) -> None:
        self.api_key = (api_key or _load_env_key()).strip()
        self.models = list(models) if models else list(FAST_MODELS)
        self.model = self.models[0] if self.models else "openrouter/free"
        self.max_history = max(2, int(max_history))
        self.decision_context: dict[str, Any] = decision_context or {}
        self.history: list[dict[str, str]] = []

    def set_context(self, decision_context: dict[str, Any] | None) -> None:
        self.decision_context = decision_context or {}

    def reset_history(self) -> None:
        self.history.clear()

    def _build_system_message(self) -> str:
        if not self.decision_context:
            return SYSTEM_PROMPT
        try:
            ctx_json = json.dumps(self.decision_context, ensure_ascii=False, default=str)
        except Exception:
            ctx_json = str(self.decision_context)
        return f"{SYSTEM_PROMPT}\n\nUser Context:\n{ctx_json}"

    def _post_openrouter(self, model_name: str, messages: list[dict[str, str]]) -> str:
        payload = {
            "model": model_name,
            "messages": messages,
            "temperature": 0.5,
            "max_tokens": 500,
        }
        data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
            "HTTP-Referer": "https://github.com/fitplan-ai",
            "X-Title": "FitPlan AI Coach",
        }
        req = request.Request(
            "https://openrouter.ai/api/v1/chat/completions",
            data=data,
            headers=headers,
            method="POST",
        )
        with request.urlopen(req, timeout=15) as resp:
            raw_body = resp.read().decode("utf-8", errors="replace")

        parsed = json.loads(raw_body)
        choices = parsed.get("choices") or []
        if not choices:
            return ""
        choice0 = choices[0] if isinstance(choices[0], dict) else {}
        msg = choice0.get("message") if isinstance(choice0.get("message"), dict) else {}
        return _extract_content(msg, choice0)

    def ask(self, user_message: str) -> str:
        text = (user_message or "").strip()
        if not text:
            return "Please enter a question about workouts, meals, or calories."

        instant = _instant_reply(text)
        if instant is not None:
            self.history.append({"role": "user", "content": text})
            self.history.append({"role": "assistant", "content": instant})
            return instant

        if not self.api_key:
            return (
                "OPENROUTER_API_KEY is missing. Set OPENROUTER_API_KEY in your environment "
                "or .env file to use live AI replies."
            )

        trimmed_history = self.history[-self.max_history :]
        messages = [{"role": "system", "content": self._build_system_message()}]
        messages.extend(trimmed_history)
        messages.append({"role": "user", "content": text})

        last_error = ""
        for model_name in self.models:
            try:
                reply = self._post_openrouter(model_name, messages)
                if reply:
                    self.model = model_name
                    self.history.append({"role": "user", "content": text})
                    self.history.append({"role": "assistant", "content": reply})
                    return reply
                last_error = f"Empty reply from {model_name}"
            except error.HTTPError as exc:
                detail = ""
                try:
                    detail = exc.read().decode("utf-8", errors="replace").strip()
                except Exception:
                    pass
                last_error = f"HTTP {exc.code} on {model_name}" + (f": {detail[:140]}" if detail else "")
            except error.URLError as exc:
                last_error = f"Network error on {model_name}: {exc.reason}"
            except Exception as exc:
                last_error = f"Error on {model_name}: {exc}"

        return f"Could not get a live reply right now ({last_error}). Please try again."
