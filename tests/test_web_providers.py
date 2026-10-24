"""Provider HTTP contracts and streaming, without contacting paid services."""
import json

import httpx
import pytest

from src.web.providers import ChatProvider, ProviderError, discover


@pytest.mark.parametrize("provider", ["ollama", "groq", "gemini"])
def test_provider_streams_text_and_usage(provider):
    def handler(request):
        body = json.loads(request.content)
        if provider == "ollama":
            assert request.url.path == "/api/chat"
            assert body["messages"][0]["role"] == "system"
            assert body["stream"] is True
            payload = '\n'.join([json.dumps({"message": {"content": "James "}}), json.dumps({"message": {"content": "Cameron"}, "done": True, "eval_count": 2, "prompt_eval_count": 20})])
        elif provider == "groq":
            assert request.headers["authorization"] == "Bearer test-secret"
            assert body["model"] == "test-model"
            payload = 'data: {"choices":[{"delta":{"content":"James "}}]}\n\ndata: {"choices":[{"delta":{"content":"Cameron"}}],"usage":{"prompt_tokens":20,"completion_tokens":2}}\n\ndata: [DONE]\n\n'
        else:
            assert request.headers["x-goog-api-key"] == "test-secret"
            assert "key=" not in str(request.url)
            assert body["systemInstruction"]["parts"][0]["text"] == "Use evidence"
            assert body["contents"][-1]["role"] == "user"
            payload = 'data: {"candidates":[{"content":{"parts":[{"text":"James "}]}}]}\n\ndata: {"candidates":[{"content":{"parts":[{"text":"Cameron"}]}}],"usageMetadata":{"promptTokenCount":20,"candidatesTokenCount":2}}\n\n'
        return httpx.Response(200, content=payload.encode())

    chunks = []
    output = ChatProvider(provider, "test-model", "test-secret", transport=httpx.MockTransport(handler)).chat([
        {"role": "system", "content": "Use evidence"}, {"role": "user", "content": "Who directed Titanic?"}
    ], on_delta=chunks.append)
    assert output.text == "James Cameron"
    assert chunks == ["James ", "Cameron"]
    assert output.usage["output_tokens"] == 2
    assert output.first_token_ms is not None


def test_provider_errors_do_not_echo_secrets():
    transport = httpx.MockTransport(lambda _: httpx.Response(403, json={"error": "test-secret appeared in upstream body"}))
    with pytest.raises(ProviderError) as error:
        ChatProvider("groq", "model", "test-secret", transport=transport).chat([{"role": "user", "content": "Hello"}])
    assert "test-secret" not in str(error.value)
    assert "cannot access" in str(error.value)


def test_gemini_discovery_filters_models_and_follows_pages():
    calls = []

    def handler(request):
        calls.append(request.url)
        if len(calls) == 1:
            return httpx.Response(200, json={"models": [
                {"name": "models/chat-a", "supportedGenerationMethods": ["generateContent"]},
                {"name": "models/embedding-a", "supportedGenerationMethods": ["embedContent"]},
            ], "nextPageToken": "next"})
        assert request.url.params["pageToken"] == "next"
        return httpx.Response(200, json={"models": [{"name": "models/chat-b", "displayName": "Chat B", "supportedGenerationMethods": ["generateContent"]}]})

    result = discover("gemini", "secret", transport=httpx.MockTransport(handler))
    assert result["available"]
    assert [row["id"] for row in result["models"]] == ["chat-a", "chat-b"]
    assert "secret" not in json.dumps(result)


def test_stream_cancellation_is_observed():
    transport = httpx.MockTransport(lambda _: httpx.Response(200, content=b'{"message":{"content":"hello"}}\n'))
    with pytest.raises(ProviderError, match="cancelled"):
        ChatProvider("ollama", "model", transport=transport).chat([{"role": "user", "content": "Hello"}], on_delta=lambda _: None, cancelled=lambda: True)
