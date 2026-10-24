"""Small HTTP adapters for discoverable Ollama, Groq, and Gemini chat models.

Provider credentials are used only in request headers. Upstream error bodies
and request URLs are never returned because they may contain credentials.
"""
from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
import json
import os
from typing import Callable
from urllib.parse import quote

import httpx


class ProviderError(RuntimeError):
    pass


def _key(provider: str, override: str | None = None) -> str:
    return override or os.getenv("GROQ_API_KEY" if provider == "groq" else "GEMINI_API_KEY", "")


def _error(response: httpx.Response, provider: str) -> None:
    if response.is_success:
        return
    messages = {400: "The model rejected this request. Check the model ID and context size.",
                401: "The API key was rejected.", 403: "The API key cannot access this model.",
                404: "The selected model was not found. Refresh the model list.",
                429: "The provider rate limit or quota was reached. Try again later."}
    raise ProviderError(f"{provider.title()}: {messages.get(response.status_code, f'Provider returned HTTP {response.status_code}.')}")


def discover(provider: str, api_key: str | None = None, *, transport=None) -> dict:
    names = {"ollama": "Ollama", "groq": "Groq", "gemini": "Gemini"}
    configured = provider == "ollama" or bool(_key(provider, api_key))
    result = {"id": provider, "name": names[provider], "configured": configured, "available": False,
              "models": [], "default_model": os.getenv("METAQA_LLM_MODEL", "qwen3:4b-instruct") if provider == "ollama" else "",
              "message": ""}
    if not configured:
        result["message"] = f"Set {'GROQ_API_KEY' if provider == 'groq' else 'GEMINI_API_KEY'} or add a session key in Connections."
        return result
    try:
        with httpx.Client(timeout=8, transport=transport) as client:
            if provider == "ollama":
                response = client.get(os.getenv("METAQA_OLLAMA_URL", "http://127.0.0.1:11434").rstrip("/") + "/api/tags")
                _error(response, provider)
                models = [{"id": item["name"], "name": item["name"]} for item in response.json().get("models", [])
                          if not any(part in item["name"].lower() for part in ("embed", "nomic"))]
            elif provider == "groq":
                response = client.get("https://api.groq.com/openai/v1/models", headers={"Authorization": f"Bearer {_key(provider, api_key)}"})
                _error(response, provider)
                models = [{"id": item["id"], "name": item["id"]} for item in response.json().get("data", [])
                          if item.get("active", True) and not any(part in item["id"].lower() for part in ("whisper", "tts", "orpheus", "guard", "safeguard"))]
            else:
                models, token = [], None
                for _ in range(10):
                    params = {"pageSize": 100}
                    if token:
                        params["pageToken"] = token
                    response = client.get("https://generativelanguage.googleapis.com/v1beta/models", params=params,
                                          headers={"x-goog-api-key": _key(provider, api_key)})
                    _error(response, provider)
                    body = response.json()
                    models.extend({"id": item["name"].removeprefix("models/"), "name": item.get("displayName", item["name"])}
                                  for item in body.get("models", []) if "generateContent" in item.get("supportedGenerationMethods", [])
                                  and not any(part in item["name"].lower() for part in ("image", "tts", "robotics", "computer-use")))
                    token = body.get("nextPageToken")
                    if not token:
                        break
            result.update(available=True, models=sorted(models, key=lambda item: item["id"]), message=f"{len(models)} chat models available")
    except ProviderError as exc:
        result["message"] = str(exc)
    except (httpx.HTTPError, ValueError, KeyError):
        result["message"] = "Ollama is not reachable. Start Ollama, then refresh models." if provider == "ollama" else f"Could not reach {names[provider]}. Check your connection and API key."
    return result


def discover_all() -> list[dict]:
    with ThreadPoolExecutor(max_workers=3) as executor:
        return list(executor.map(discover, ["ollama", "groq", "gemini"]))


@dataclass
class ChatOutput:
    text: str
    usage: dict
    first_token_ms: float | None = None


class ChatProvider:
    def __init__(self, provider: str, model: str, api_key: str | None = None, *, transport=None):
        self.provider, self.model, self.transport = provider, model, transport
        self.api_key = _key(provider, api_key) if provider != "ollama" else ""
        if provider != "ollama" and not self.api_key:
            raise ProviderError(f"Add a {provider.title()} API key in Connections, or configure its environment variable on the server.")
        if not model:
            raise ProviderError("Choose a chat model before sending a message.")

    def chat(self, messages: list[dict], *, on_delta: Callable[[str], None] | None = None,
             cancelled: Callable[[], bool] = lambda: False, max_tokens: int = 2048) -> ChatOutput:
        import time
        started = time.perf_counter()
        first_token_ms, pieces, usage = None, [], {}
        streaming = on_delta is not None
        headers = {"Content-Type": "application/json"}
        if self.provider == "ollama":
            url = os.getenv("METAQA_OLLAMA_URL", "http://127.0.0.1:11434").rstrip("/") + "/api/chat"
            payload = {"model": self.model, "messages": messages, "stream": streaming,
                       "options": {"temperature": 0, "num_predict": max_tokens, "num_ctx": int(os.getenv("METAQA_OLLAMA_CONTEXT", "8192"))}, "keep_alive": "10m"}
            # Supported by current Ollama; avoids returning internal reasoning.
            payload["think"] = False
        elif self.provider == "groq":
            url = "https://api.groq.com/openai/v1/chat/completions"
            headers["Authorization"] = f"Bearer {self.api_key}"
            payload = {"model": self.model, "messages": messages, "temperature": 0, "max_completion_tokens": max_tokens, "stream": streaming}
            if streaming:
                payload["stream_options"] = {"include_usage": True}
        else:
            action = "streamGenerateContent?alt=sse" if streaming else "generateContent"
            url = f"https://generativelanguage.googleapis.com/v1beta/models/{quote(self.model.removeprefix('models/'), safe='-._')}:{action}"
            headers["x-goog-api-key"] = self.api_key
            payload = {"contents": [{"role": "model" if item["role"] == "assistant" else "user", "parts": [{"text": item["content"]}]} for item in messages if item["role"] != "system"],
                       "generationConfig": {"temperature": 0, "maxOutputTokens": max_tokens}}
            system = "\n\n".join(item["content"] for item in messages if item["role"] == "system")
            if system:
                payload["systemInstruction"] = {"parts": [{"text": system}]}

        def consume(body: dict) -> str:
            nonlocal usage
            if self.provider == "ollama":
                if body.get("error"):
                    raise ProviderError("Ollama could not complete this request. Check its model logs.")
                if body.get("done"):
                    usage = {"input_tokens": body.get("prompt_eval_count"), "output_tokens": body.get("eval_count"), "eval_duration_ns": body.get("eval_duration")}
                return body.get("message", {}).get("content", "")
            if self.provider == "groq":
                if body.get("error"):
                    raise ProviderError("Groq interrupted this response. Try again.")
                raw = body.get("usage") or body.get("x_groq", {}).get("usage")
                if raw:
                    usage = {"input_tokens": raw.get("prompt_tokens"), "output_tokens": raw.get("completion_tokens")}
                choices = body.get("choices", [])
                return (choices[0].get("delta" if streaming else "message", {}).get("content") or "") if choices else ""
            if body.get("error"):
                raise ProviderError("Gemini interrupted this response. Try again.")
            raw = body.get("usageMetadata", {})
            if raw:
                usage = {"input_tokens": raw.get("promptTokenCount"), "output_tokens": raw.get("candidatesTokenCount")}
            candidates = body.get("candidates", [])
            if candidates and candidates[0].get("finishReason") in {"SAFETY", "RECITATION", "BLOCKLIST", "PROHIBITED_CONTENT"}:
                raise ProviderError("Gemini did not return an answer for this request.")
            return "".join(part.get("text", "") for part in (candidates[0].get("content", {}).get("parts", []) if candidates else []) if not part.get("thought"))

        try:
            with httpx.Client(timeout=httpx.Timeout(180, connect=10), transport=self.transport) as client:
                if not streaming:
                    response = client.post(url, headers=headers, json=payload)
                    _error(response, self.provider)
                    pieces.append(consume(response.json()))
                else:
                    with client.stream("POST", url, headers=headers, json=payload) as response:
                        _error(response, self.provider)
                        for line in response.iter_lines():
                            if cancelled():
                                raise ProviderError("Run cancelled")
                            if not line or line.startswith(":"):
                                continue
                            if self.provider != "ollama":
                                if not line.startswith("data:"):
                                    continue
                                line = line[5:].strip()
                            if line == "[DONE]":
                                break
                            text = consume(json.loads(line))
                            if text:
                                if first_token_ms is None:
                                    first_token_ms = (time.perf_counter() - started) * 1000
                                pieces.append(text)
                                on_delta(text)
            result = "".join(pieces).strip()
            if not result:
                raise ProviderError(f"{self.provider.title()} returned no answer text. Try another model.")
            return ChatOutput(result, usage, first_token_ms)
        except httpx.HTTPError:
            raise ProviderError(f"Cannot reach {self.provider.title()}. Check the service, network, and model configuration.") from None
        except (ValueError, KeyError, TypeError):
            raise ProviderError(f"{self.provider.title()} returned an invalid response.") from None
