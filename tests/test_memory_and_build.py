import pytest

from helpers import FakeCollection, fake_embed
from mira import config
from mira.memory import MemoryStore
from mira.tools import build_registry
from mira.voice import build_live_config


def make_store():
    return MemoryStore(collection=FakeCollection(), embed=fake_embed)


# ---------- memory ----------

def test_empty_memory():
    assert make_store().search("anything") == "No memories stored."


def test_save_and_find():
    store = make_store()
    assert store.add("My favourite food is biryani") == "Memory saved."
    assert "biryani" in store.search("favourite food")


def test_same_fact_is_not_saved_twice():
    store = make_store()
    store.add("I live in Pakistan")
    store.add("  i live in pakistan ")
    assert store._collection.count() == 1


def test_empty_memory_is_rejected():
    store = make_store()
    assert store.add("   ").startswith("Error")
    assert store._collection.count() == 0


def test_search_returns_at_most_n_results():
    store = MemoryStore(collection=FakeCollection(), embed=fake_embed, n_results=2)
    for text in ["alpha", "beta", "gamma", "delta"]:
        store.add(text)
    assert len(store.search("alpha").splitlines()) == 2


# ---------- config ----------

def test_missing_key_gives_clear_error(monkeypatch):
    monkeypatch.delenv("SOME_MISSING_KEY", raising=False)
    with pytest.raises(RuntimeError, match="SOME_MISSING_KEY"):
        config.get_key("SOME_MISSING_KEY")


def test_present_key_is_returned(monkeypatch):
    monkeypatch.setenv("SOME_KEY", "abc")
    assert config.get_key("SOME_KEY") == "abc"


# ---------- the whole tool set ----------

def full_registry():
    return build_registry(make_store())


def test_all_expected_tools_exist():
    assert set(full_registry().names()) == {
        "get_current_time",
        "get_current_weather",
        "web_search",
        "google_sheet_add_row",
        "google_sheet_read",
        "google_sheet_search",
        "google_sheet_update_cell",
        "google_sheet_delete_row",
        "read_latest_email",
        "send_email",
        "save_memory",
        "read_memory",
    }


def test_only_the_dangerous_tools_are_risky():
    assert set(full_registry().risky_names()) == {
        "send_email",
        "google_sheet_add_row",
        "google_sheet_update_cell",
        "google_sheet_delete_row",
    }


def test_every_schema_is_well_formed():
    for item in full_registry().schema():
        function = item["function"]
        assert function["name"] and function["description"]
        assert function["parameters"]["type"] == "object"
        required = function["parameters"]["required"]
        assert set(required) <= set(function["parameters"]["properties"])


def test_risky_tools_are_declined_by_default():
    registry = full_registry()
    result = registry.run("send_email", {"receiver": "a@b.com", "subject": "s", "body": "b"})
    assert "did not approve" in result


def test_memory_tools_work_through_the_registry():
    registry = full_registry()
    registry.run("save_memory", {"memory": "Bear likes tea"})
    assert "tea" in registry.run("read_memory", {"query": "tea"})


def test_voice_config_has_every_tool_and_the_prompt():
    registry = full_registry()
    live = build_live_config(registry, "PROMPT")

    declared = [t["name"] for t in live["tools"][0]["function_declarations"]]
    assert declared == registry.names()
    assert live["system_instruction"] == "PROMPT"
    assert live["response_modalities"] == ["AUDIO"]
