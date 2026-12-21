"""Configurable Gemini-first LLM client that never silently triggers paid API fallback."""

from __future__ import annotations

import json
import logging
import re
from datetime import datetime, timedelta, timezone
from typing import Any

import httpx

from app.config import RuntimeConfig

logger = logging.getLogger(__name__)


class LLMQuotaOrAuthError(Exception):
    def __init__(self, message: str, cooldown_minutes: int = 30) -> None:
        super().__init__(message)
        self.cooldown_minutes = cooldown_minutes


def _redact_secrets(text: str) -> str:
    """Scrub API keys, query tokens, and bearer tokens from any error strings before DB/log persistence."""
    if not text:
        return ""
    scrubbed = re.sub(r"([?&](?:key|api_key|token)=)[^&\s'\"]+", r"\1REDACTED", text, flags=re.IGNORECASE)
    scrubbed = re.sub(r"(Bearer\s+)[A-Za-z0-9._-]+", r"\1REDACTED", scrubbed, flags=re.IGNORECASE)
    scrubbed = re.sub(r"\b(AQ\.[A-Za-z0-9_-]{8,}|AIza[A-Za-z0-9_-]{12,}|sb_secret_[A-Za-z0-9_-]+)\b", "REDACTED_KEY", scrubbed)
    return scrubbed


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
        self._mem_cooldown: dict[str, datetime] = {}

    def _in_cooldown(self, provider: str) -> bool:
        mem_until = self._mem_cooldown.get(provider)
        if mem_until and datetime.now(timezone.utc) < mem_until:
            return True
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
            safe_err = _redact_secrets(str(exc))
            self._mem_cooldown[provider] = datetime.now(timezone.utc) + timedelta(minutes=exc.cooldown_minutes)
            logger.warning("LLM provider %s quota/auth limit reached (%s); pausing AI calls for %dm.", provider, safe_err, exc.cooldown_minutes)
            self.store.record_api_usage(provider, success=False, cooldown_minutes=exc.cooldown_minutes, error=safe_err)
            return None
        except Exception as exc:
            safe_err = _redact_secrets(str(exc))
            logger.warning("LLM call failed (%s): %s", provider, safe_err)
            self.store.record_api_usage(provider, success=False, error=safe_err)
            return None

    async def _discover_gemini_models(self, client: httpx.AsyncClient) -> list[str]:
        """Discover active generateContent Flash models available to this API key."""
        try:
            resp = await client.get("https://generativelanguage.googleapis.com/v1beta/models")
            if resp.status_code != 200:
                return []
            models = resp.json().get("models") or []
            flash_candidates: list[str] = []
            other_candidates: list[str] = []
            for item in models:
                methods = item.get("supportedGenerationMethods") or []
                if "generateContent" not in methods:
                    continue
                name = str(item.get("name", "")).removeprefix("models/")
                if not name or "embedding" in name or "tts" in name or "image" in name:
                    continue
                if "flash" in name:
                    flash_candidates.append(name)
                elif "gemini" in name:
                    other_candidates.append(name)
            return [*flash_candidates[:4], *other_candidates[:2]]
        except Exception:
            return []

    async def _call_gemini(self, api_key: str, model: str, system_prompt: str, user_prompt: str) -> dict[str, Any]:
        # Pass key exclusively in x-goog-api-key header (never in URL query string)
        headers = {
            "Content-Type": "application/json",
            "x-goog-api-key": api_key,
        }
        payload = {
            "systemInstruction": {"parts": [{"text": system_prompt}]},
            "contents": [{"role": "user", "parts": [{"text": user_prompt}]}],
            "generationConfig": {"temperature": 0.2, "responseMimeType": "application/json"},
        }
        models_to_try = [model]
        for fallback_m in ("gemini-2.5-flash", "gemini-2.5-flash-lite", "gemini-2.0-flash", "gemini-flash-latest"):
            if fallback_m not in models_to_try:
                models_to_try.append(fallback_m)

        # Always try Google AI Studio (generativelanguage.googleapis.com) first (even for AQ. keys)
        endpoints = [
            "https://generativelanguage.googleapis.com/v1beta/models/{m}:generateContent",
            "https://aiplatform.googleapis.com/v1/publishers/google/models/{m}:generateContent",
        ]

        last_err: Exception | None = None
        async with httpx.AsyncClient(timeout=35.0, headers=headers) as client:
            for ep_idx, ep_template in enumerate(endpoints):
                discovered_added = False
                idx = 0
                while idx < len(models_to_try):
                    m_name = models_to_try[idx]
                    idx += 1
                    url = ep_template.format(m=m_name)
                    resp = await client.post(url, json=payload)
                    if resp.status_code == 429:
                        raise LLMQuotaOrAuthError(
                            f"Gemini HTTP 429: {_redact_secrets(resp.text[:200])}",
                            cooldown_minutes=30,
                        )
                    if resp.status_code in (401, 403):
                        last_err = LLMQuotaOrAuthError(
                            f"Gemini HTTP {resp.status_code}: {_redact_secrets(resp.text[:200])}",
                            cooldown_minutes=60,
                        )
                        # Break inner model loop to try alternate endpoint (e.g. AI Studio vs Vertex)
                        break
                    if resp.status_code == 404:
                        last_err = RuntimeError(f"Gemini HTTP 404 for {url}")
                        if ep_idx == 0 and not discovered_added:
                            discovered_added = True
                            for dm in await self._discover_gemini_models(client):
                                if dm not in models_to_try:
                                    models_to_try.append(dm)
                        continue
                    resp.raise_for_status()
                    body = resp.json()
                    text = body["candidates"][0]["content"]["parts"][0]["text"]
                    return _extract_json(text)

        if isinstance(last_err, LLMQuotaOrAuthError):
            raise last_err
        raise last_err or RuntimeError("No accessible Gemini model endpoint succeeded.")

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
