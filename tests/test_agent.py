import json

import pytest

from helpers import ask_tools, call, make_agent, say


def tool_calls_are_answered(history):
    """Every assistant tool call must be followed by a tool message with its id."""
    pending = set()

    for message in history:
        if message["role"] == "assistant" and message.get("tool_calls"):
            pending |= {c["id"] for c in message["tool_calls"]}
        elif message["role"] == "tool":
            pending.discard(message["tool_call_id"])

    return not pending


def test_plain_answer_is_saved_once():
    agent, _ = make_agent([say("Hello!")])

    assert agent.run_turn("hi") == "Hello!"
    roles = [m["role"] for m in agent.history]
    assert roles == ["system", "user", "assistant"]


def test_tool_then_answer():
    args = json.dumps({"text": "ping"})
    agent, llm = make_agent([ask_tools(call("echo", args)), say("Done: ping")])

    assert agent.run_turn("echo ping") == "Done: ping"

    # The second request must contain the tool result.
    second_request = llm.calls[1][0]
    assert second_request[-1]["role"] == "tool"
    assert second_request[-1]["content"] == "ping"
    assert tool_calls_are_answered(agent.history)


def test_chained_tool_rounds():
    script = [
        ask_tools(call("echo", json.dumps({"text": "one"}), "a")),
        ask_tools(call("echo", json.dumps({"text": "two"}), "b")),
        say("Both done"),
    ]
    agent, llm = make_agent(script)

    assert agent.run_turn("do two things") == "Both done"
    assert len(llm.calls) == 3
    assert tool_calls_are_answered(agent.history)


def test_several_calls_in_one_round():
    script = [
        ask_tools(
            call("echo", json.dumps({"text": "x"}), "a"),
            call("echo", json.dumps({"text": "y"}), "b"),
        ),
        say("ok"),
    ]
    agent, _ = make_agent(script)
    agent.run_turn("go")

    tool_messages = [m for m in agent.history if m["role"] == "tool"]
    assert [m["content"] for m in tool_messages] == ["x", "y"]


def test_round_limit_forces_a_final_answer_without_tools():
    endless = [ask_tools(call("echo", json.dumps({"text": "x"}), f"c{i}")) for i in range(3)]
    agent, llm = make_agent(endless + [say("Giving up")], max_rounds=3)

    assert agent.run_turn("loop") == "Giving up"
    assert llm.calls[-1][1] is None  # last request had tools switched off
    assert tool_calls_are_answered(agent.history)


def test_failing_tool_does_not_break_the_chat():
    agent, _ = make_agent(
        [ask_tools(call("boom")), say("The tool failed."), say("Still here.")]
    )

    assert agent.run_turn("break it") == "The tool failed."
    assert agent.run_turn("hello again") == "Still here."
    assert tool_calls_are_answered(agent.history)


def test_invalid_json_arguments_are_reported():
    agent, llm = make_agent([ask_tools(call("echo", "{not json")), say("ok")])
    agent.run_turn("x")

    tool_message = llm.calls[1][0][-1]
    assert tool_message["content"].startswith("Error")


def test_unknown_tool_is_reported():
    agent, llm = make_agent([ask_tools(call("does_not_exist")), say("ok")])
    agent.run_turn("x")
    assert "unknown tool" in llm.calls[1][0][-1]["content"]


def test_risky_tool_declined_is_not_run():
    agent, llm = make_agent(
        [ask_tools(call("send", json.dumps({"to": "bob"}))), say("Cancelled.")],
        confirm=lambda text: False,
    )

    assert agent.run_turn("send it") == "Cancelled."
    assert "did not approve" in llm.calls[1][0][-1]["content"]


def test_risky_tool_approved_runs():
    agent, llm = make_agent(
        [ask_tools(call("send", json.dumps({"to": "bob"}))), say("Sent.")],
        confirm=lambda text: True,
    )

    agent.run_turn("send it")
    assert llm.calls[1][0][-1]["content"] == "sent to bob"


def test_llm_failure_rolls_back_the_turn():
    agent, _ = make_agent([RuntimeError("network down"), say("Back again")])
    before = list(agent.history)

    with pytest.raises(RuntimeError):
        agent.run_turn("hello")

    assert agent.history == before  # nothing half-finished is left behind
    assert agent.run_turn("hello again") == "Back again"


def test_failure_after_a_tool_round_also_rolls_back():
    script = [
        ask_tools(call("echo", json.dumps({"text": "x"}))),
        RuntimeError("boom"),
    ]
    agent, _ = make_agent(script)

    with pytest.raises(RuntimeError):
        agent.run_turn("hello")

    assert [m["role"] for m in agent.history] == ["system"]


def test_empty_answer_gets_a_fallback():
    agent, _ = make_agent([say("")])
    assert agent.run_turn("hi")


def test_history_is_trimmed_but_stays_valid():
    script = [ask_tools(call("echo", json.dumps({"text": "x"}), f"id{i}")) if i % 2 == 0 else say("ok") for i in range(20)]
    agent, _ = make_agent(script, history_limit=6)

    for i in range(10):
        agent.run_turn(f"question {i}")

    assert agent.history[0]["role"] == "system"
    assert len(agent.history) <= 6 + 1 + 3
    assert tool_calls_are_answered(agent.history)
    assert agent.history[1]["role"] == "user"
