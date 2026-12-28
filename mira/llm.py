"""Gemini adapter: turns the OpenAI-style SDK reply into our own LLMReply."""

from . import config
from .agent import LLMReply, ToolCall


def _extra_content(call):
    """Find Gemini's extra data (the thought signature) on a tool call."""
    extra = getattr(call, "extra_content", None)

    if not extra and hasattr(call, "model_dump"):
        extra = call.model_dump().get("extra_content")

    return extra or None


class GeminiLLM:

    def __init__(self, client=None):
        self._client = client

    def _get_client(self):
        # Imported here so the rest of Mira (and the tests) never need the SDK.
        if self._client is None:
            api_key = config.get_key("GEMINI_API_KEY")  # clear message if missing

            from openai import OpenAI

            self._client = OpenAI(
                api_key=api_key,
                base_url=config.GEMINI_BASE_URL,
                timeout=config.REQUEST_TIMEOUT,
                max_retries=config.LLM_RETRIES,
            )
        return self._client

    def complete(self, messages, tools=None):
        request = {"model": config.CHAT_MODEL, "messages": messages}

        if tools:
            request["tools"] = tools
            request["reasoning_effort"] = "low"

        response = self._get_client().chat.completions.create(**request)
        message = response.choices[0].message

        calls = [
            ToolCall(
                id=call.id,
                name=call.function.name,
                arguments=call.function.arguments or "{}",
                extra=_extra_content(call),
            )
            for call in (message.tool_calls or [])
        ]

        return LLMReply(content=message.content or "", tool_calls=calls)
