"""عميل لأي خدمة متوافقة مع OpenAI Chat Completions.

بيشتغل مع OpenAI وAzure OpenAI وTogether وGroq وOllama وvLLM وأي سيرفر محلي
بيتكلم نفس الـ API. كله بمكتبة بايثون القياسية، مفيش أي تثبيت مطلوب.
"""
from __future__ import annotations

import json
import time
import urllib.error
import urllib.request


class ChatClient:
    def __init__(self, base_url: str, model: str, api_key: str = "", temperature: float = 0.3,
                 timeout: int = 60, max_retries: int = 2, system_prompt: str = ""):
        self.base_url = base_url.rstrip("/")
        self.model = model
        self.api_key = api_key
        self.temperature = temperature
        self.timeout = timeout
        self.max_retries = max_retries
        self.system_prompt = system_prompt

    def build_messages(self, turns: list[str]) -> list[dict]:
        msgs: list[dict] = []
        if self.system_prompt:
            msgs.append({"role": "system", "content": self.system_prompt})
        for i, turn in enumerate(turns):
            role = "assistant" if i % 2 == 1 else "user"
            msgs.append({"role": role, "content": turn})
        if msgs and msgs[-1]["role"] == "assistant":
            msgs.append({"role": "user", "content": "كمّل"})
        return msgs

    def send(self, turns: list[str]) -> dict:
        payload = {
            "model": self.model,
            "messages": self.build_messages(turns),
            "temperature": self.temperature,
        }
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        headers = {"Content-Type": "application/json"}
        if self.api_key:
            headers["Authorization"] = f"Bearer {self.api_key}"

        last_err = ""
        for attempt in range(self.max_retries + 1):
            started = time.time()
            req = urllib.request.Request(f"{self.base_url}/chat/completions", data=body,
                                         headers=headers, method="POST")
            try:
                with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                    data = json.loads(resp.read().decode("utf-8"))
                text = (data.get("choices") or [{}])[0].get("message", {}).get("content", "")
                return {"text": text or "", "latency_ms": round((time.time() - started) * 1000, 1), "error": None}
            except urllib.error.HTTPError as exc:
                detail = exc.read().decode("utf-8", "replace")[:300]
                last_err = f"HTTP {exc.code}: {detail}"
                if exc.code in (429, 500, 502, 503, 504) and attempt < self.max_retries:
                    time.sleep(1.5 * (attempt + 1))
                    continue
                break
            except (urllib.error.URLError, TimeoutError, OSError, ValueError) as exc:
                last_err = f"{type(exc).__name__}: {exc}"
                if attempt < self.max_retries:
                    time.sleep(1.5 * (attempt + 1))
                    continue
                break
        return {"text": "", "latency_ms": None, "error": last_err}
