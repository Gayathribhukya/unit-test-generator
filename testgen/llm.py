"""Minimal LLM client for any OpenAI-compatible chat completions API.

Works with Groq, Gemini (OpenAI-compat endpoint), OpenRouter, etc.
Configure with environment variables or constructor arguments:

    LLM_API_KEY   your key
    LLM_BASE_URL  default: https://api.groq.com/openai/v1
    LLM_MODEL     default: openai/gpt-oss-120b

Model names change over time (older Groq models get retired), so check your
provider's model list if you get a 404.
"""
import os
import time

import requests


class LLMError(RuntimeError):
    pass


class LLMClient:
    def __init__(self, api_key=None, base_url=None, model=None, timeout=90):
        self.api_key = api_key or os.getenv("LLM_API_KEY")
        self.base_url = (base_url or os.getenv("LLM_BASE_URL")
                         or "https://api.groq.com/openai/v1").rstrip("/")
        self.model = model or os.getenv("LLM_MODEL") or "openai/gpt-oss-120b"
        self.timeout = timeout
        if not self.api_key:
            raise LLMError("No API key. Set LLM_API_KEY (see README).")

    def complete(self, system: str, user: str, temperature: float = 0.2) -> str:
        payload = {
            "model": self.model,
            "temperature": temperature,
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
        }
        headers = {"Authorization": f"Bearer {self.api_key}"}
        url = f"{self.base_url}/chat/completions"

        last_err = None
        for attempt in range(5):
            try:
                r = requests.post(url, json=payload, headers=headers,
                                  timeout=self.timeout)
            except requests.RequestException as e:
                last_err = str(e)
                time.sleep(2 ** attempt)
                continue

            if r.status_code == 429 or r.status_code >= 500:
                last_err = f"HTTP {r.status_code}: {r.text[:200]}"
                try:
                    wait = float(r.headers.get("retry-after", 0))
                except ValueError:
                    wait = 0
                wait = min(max(wait, 15), 65)  # rate limits reset per minute
                print(f"    (rate limited or server busy, waiting {wait:.0f}s)")
                time.sleep(wait)
                continue

            if r.status_code >= 400:
                raise LLMError(f"HTTP {r.status_code}: {r.text[:300]}")

            try:
                return r.json()["choices"][0]["message"]["content"]
            except (KeyError, ValueError, IndexError) as e:
                raise LLMError(f"Unexpected response format: {e}")

        raise LLMError(f"LLM request failed after retries: {last_err}")
