"""Gemini 3 needs its 'thought signature' sent back with every tool request."""

import json
from types import SimpleNamespace

from helpers import FakeLLM, ask_tools, make_registry, say
from mira.agent import Agent, ToolCall
from mira.llm import GeminiLLM

SIGNATURE = {"google": {"thought_signature": "abc123"}}


def test_agent_sends_the_signature_back():
    call = ToolCall("c1", "echo", json.dumps({"text": "x"}), extra=SIGNATURE)
    llm = FakeLLM([ask_tools(call), say("done")])
    agent = Agent(llm, make_registry(), "SYSTEM")

    agent.run_turn("go")

    sent = llm.calls[1][0]
    assistant = next(m for m in sent if m.get("tool_calls"))
    assert assistant["tool_calls"][0]["extra_content"] == SIGNATURE


def test_calls_without_a_signature_stay_clean():
    call = ToolCall("c1", "echo", json.dumps({"text": "x"}))
    llm = FakeLLM([ask_tools(call), say("done")])
    Agent(llm, make_registry(), "SYSTEM").run_turn("go")

    assistant = next(m for m in llm.calls[1][0] if m.get("tool_calls"))
    assert "extra_content" not in assistant["tool_calls"][0]


class FakeToolCall:
    """Looks like the SDK object: the extra field exists only inside model_dump."""

    id = "c1"
    function = SimpleNamespace(name="echo", arguments="{}")

    def model_dump(self):
        return {"id": "c1", "extra_content": SIGNATURE}


class FakeClient:
    def __init__(self, call):
        message = SimpleNamespace(content=None, tool_calls=[call])
        reply = SimpleNamespace(choices=[SimpleNamespace(message=message)])
        self.chat = SimpleNamespace(
            completions=SimpleNamespace(create=lambda **kwargs: reply)
        )


def test_adapter_captures_the_signature_from_the_sdk_object():
    reply = GeminiLLM(client=FakeClient(FakeToolCall())).complete([], [])
    assert reply.tool_calls[0].extra == SIGNATURE


def test_adapter_captures_the_signature_from_an_attribute():
    call = SimpleNamespace(
        id="c1",
        function=SimpleNamespace(name="echo", arguments="{}"),
        extra_content=SIGNATURE,
    )
    reply = GeminiLLM(client=FakeClient(call)).complete([], [])
    assert reply.tool_calls[0].extra == SIGNATURE
