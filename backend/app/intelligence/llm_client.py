"""Configurable Gemini-first LLM client that never silently triggers paid API fallback."""

from __future__ import annotations

import json
import logging
import re
from datetime import datetime, timezone
from typing import Any

import httpx

from app.config import RuntimeConfig

logger = logging.getLogger(__name__)


class LLMQuotaOrAuthError(Exception):
    def __init__(self, message: str, cooldown_minutes: int = 30) -> None:
        super().__init__(message)
        self.cooldown_minutes = cooldown_minutes


def _extract_json(text: str) -> dict[str, Any]:
    cleaned = (text or "").strip()
    fence = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", cleaned, re.DOTALL)
    if fence:
        cleaned = fence.group(1)
    else:
        brace = re.search(r"\{.*\}", cleaned, re.DOTALL)
        if brace:
            cleaned = brace.group(0)
    return json.loads(cleaned)


class ConfigurableLLMClient:
    """
    Calls the configured LLM provider (Gemini free tier by default).
    Strictly never switches to a paid provider silently if quota is exhausted.
    """

    def __init__(self, config: RuntimeConfig, store: Any) -> None:
        self.config = config
        self.store = store

    def _in_cooldown(self, provider: str) -> bool:
        try:
            states = {s["provider"]: s for s in self.store.get_api_quota_states()}
        except Exception:
            return False
        st = states.get(provider)
        if not st or not st.get("quota_exhausted_until"):
            return False
        try:
            until = datetime.fromisoformat(str(st["quota_exhausted_until"]).replace("Z", "+00:00"))
            return datetime.now(timezone.utc) < until
        except ValueError:
            return False

    async def generate_json(self, system_prompt: str, user_prompt: str) -> tuple[dict[str, Any], str, str] | None:
        provider = str(self.config.get("ai_provider") or "gemini").lower().strip()
        model = str(self.config.get("ai_model") or "gemini-2.5-flash").strip()

        if provider == "rule_based":
            return None

        if self._in_cooldown(provider):
            logger.info("Provider %s is in quota cooldown; using rule-based fallback and queuing.", provider)
            return None

        key_map = {
            "gemini": self.config.base.gemini_api_key.strip(),
            "groq": self.config.base.groq_api_key.strip(),
            "openrouter": self.config.base.openrouter_api_key.strip(),
            "openai": self.config.base.openai_api_key.strip(),
        }
        api_key = key_map.get(provider, "")
        if not api_key:
            return None

        try:
            if provider == "gemini":
                data = await self._call_gemini(api_key, model or "gemini-2.5-flash", system_prompt, user_prompt)
            elif provider in {"groq", "openrouter", "openai"}:
                data = await self._call_openai_compat(provider, api_key, model, system_prompt, user_prompt)
            else:
                return None

            self.store.record_api_usage(provider, success=True)
            return data, provider, model
        except LLMQuotaOrAuthError as exc:
            logger.warning("LLM provider %s quota/auth limit reached (%s); pausing AI calls for %dm.", provider, exc, exc.cooldown_minutes)
            self.store.record_api_usage(provider, success=False, cooldown_minutes=exc.cooldown_minutes, error=str(exc))
            return None
        except Exception as exc:
            logger.warning("LLM call failed (%s): %s", provider, exc)
            self.store.record_api_usage(provider, success=False, error=str(exc))
            return None

    async def _call_gemini(self, api_key: str, model: str, system_prompt: str, user_prompt: str) -> dict[str, Any]:
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
        payload = {
            "system_instruction": {"parts": [{"text": system_prompt}]},
            "contents": [{"role": "user", "parts": [{"text": user_prompt}]}],
            "generationConfig": {"temperature": 0.2, "responseMimeType": "application/json"},
        }
        async with httpx.AsyncClient(timeout=35.0) as client:
            resp = await client.post(url, params={"key": api_key}, json=payload)
        if resp.status_code in (401, 403, 429):
            cooldown = 60 if resp.status_code in (401, 403) else 30
            raise LLMQuotaOrAuthError(f"Gemini HTTP {resp.status_code}: {resp.text[:200]}", cooldown_minutes=cooldown)
        resp.raise_for_status()
        body = resp.json()
        text = body["candidates"][0]["content"]["parts"][0]["text"]
        return _extract_json(text)

    async def _call_openai_compat(
        self,
        provider: str,
        api_key: str,
        model: str,
        system_prompt: str,
        user_prompt: str,
    ) -> dict[str, Any]:
        endpoints = {
            "groq": "https://api.groq.com/openai/v1/chat/completions",
            "openrouter": "https://openrouter.ai/api/v1/chat/completions",
            "openai": (self.config.base.openai_base_url or "https://api.openai.com/v1").rstrip("/") + "/chat/completions",
        }
        headers = {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"}
        payload = {
            "model": model,
            "temperature": 0.2,
            "response_format": {"type": "json_object"},
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
        }
        async with httpx.AsyncClient(timeout=35.0, headers=headers) as client:
            resp = await client.post(endpoints[provider], json=payload)
        if resp.status_code in (401, 402, 403, 429):
            raise LLMQuotaOrAuthError(f"{provider} HTTP {resp.status_code}: {resp.text[:200]}", cooldown_minutes=30)
        resp.raise_for_status()
        body = resp.json()
        return _extract_json(body["choices"][0]["message"]["content"])
