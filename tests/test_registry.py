from helpers import make_registry
from mira.tools.base import DECLINED_MESSAGE


def test_run_returns_text():
    assert make_registry().run("echo", {"text": "hi"}) == "hi"


def test_unknown_tool_returns_error():
    assert make_registry().run("nope", {}).startswith("Error")


def test_failing_tool_does_not_raise():
    assert make_registry().run("boom", {}).startswith("Error")


def test_wrong_arguments_do_not_raise():
    result = make_registry().run("echo", {"wrong": 1})
    assert result.startswith("Error")


def test_arguments_must_be_an_object():
    assert make_registry().run("echo", "text").startswith("Error")


def test_duplicate_names_are_rejected():
    registry = make_registry()
    try:
        registry.register(registry.get("echo"))
    except ValueError:
        return
    raise AssertionError("duplicate tool was accepted")


def test_schema_is_built_from_tools():
    names = [item["function"]["name"] for item in make_registry().schema()]
    assert names == ["echo", "boom", "send"]


def test_risky_tool_without_confirm_is_declined():
    log = []
    registry = make_registry(log)
    assert registry.run("send", {"to": "a"}) == DECLINED_MESSAGE
    assert log == []


def test_risky_tool_declined_by_user():
    log = []
    registry = make_registry(log)
    assert registry.run("send", {"to": "a"}, confirm=lambda text: False) == DECLINED_MESSAGE
    assert log == []


def test_risky_tool_approved_by_user_runs():
    log = []
    registry = make_registry(log)
    assert registry.run("send", {"to": "a"}, confirm=lambda text: True) == "sent to a"
    assert log == ["a"]


def test_confirmation_shows_description():
    seen = []
    make_registry().run("send", {"to": "bob"}, confirm=lambda text: seen.append(text) or False)
    assert seen == ["Send to bob"]


def test_safe_tool_never_asks():
    asked = []
    make_registry().run("echo", {"text": "x"}, confirm=lambda text: asked.append(text))
    assert asked == []
