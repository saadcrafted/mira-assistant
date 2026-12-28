"""Shared fakes. None of them need an API key, an account or the internet."""

import copy

from mira.agent import Agent, LLMReply, ToolCall
from mira.tools.base import Tool, ToolRegistry


class FakeLLM:
    """Plays back a script: each item is an LLMReply or an Exception to raise."""

    def __init__(self, script):
        self.script = list(script)
        self.calls = []  # (messages snapshot, tools) for every request

    def complete(self, messages, tools=None):
        self.calls.append((copy.deepcopy(messages), tools))
        item = self.script.pop(0)

        if isinstance(item, Exception):
            raise item

        return item


def say(text):
    return LLMReply(content=text)


def call(name, arguments="{}", call_id="c1"):
    return ToolCall(id=call_id, name=name, arguments=arguments)


def ask_tools(*calls):
    return LLMReply(content="", tool_calls=list(calls))


def make_registry(log=None):
    """A tiny registry: echo, boom (always fails) and send (risky)."""
    log = log if log is not None else []
    registry = ToolRegistry()

    registry.register(
        Tool(
            "echo",
            "Repeat text.",
            lambda text: text,
            parameters={
                "type": "object",
                "properties": {"text": {"type": "string"}},
                "required": ["text"],
            },
        )
    )
    registry.register(Tool("boom", "Always fails.", lambda: 1 / 0))
    registry.register(
        Tool(
            "send",
            "Pretend to send something.",
            lambda to: log.append(to) or f"sent to {to}",
            parameters={
                "type": "object",
                "properties": {"to": {"type": "string"}},
                "required": ["to"],
            },
            risky=True,
            describe=lambda to: f"Send to {to}",
        )
    )
    return registry


def make_agent(script, confirm=None, **kwargs):
    llm = FakeLLM(script)
    agent = Agent(llm, make_registry(), "SYSTEM", confirm=confirm, **kwargs)
    return agent, llm


class FakeSheet:
    """Looks like a gspread worksheet, kept in memory."""

    def __init__(self, records):
        self.records = records
        self.appended = []
        self.updated = []
        self.deleted = []

    def get_all_records(self):
        return self.records

    def append_row(self, row):
        self.appended.append(row)

    def update(self, range_name, values):
        self.updated.append((range_name, values))

    def delete_rows(self, index):
        self.deleted.append(index)


class FakeCollection:
    """Looks like a Chroma collection, kept in a dict."""

    def __init__(self):
        self.items = {}

    def upsert(self, ids, documents, embeddings):
        for item_id, document, embedding in zip(ids, documents, embeddings):
            self.items[item_id] = (document, embedding)

    def count(self):
        return len(self.items)

    def query(self, query_embeddings, n_results):
        query = query_embeddings[0]
        ranked = sorted(
            self.items.values(),
            key=lambda item: sum((a - b) ** 2 for a, b in zip(item[1], query)),
        )
        return {"documents": [[document for document, _ in ranked[:n_results]]]}


def fake_embed(text):
    """Tiny made-up embedding: letter counts. Similar words give similar numbers."""
    text = text.lower()
    return [float(text.count(letter)) for letter in "aeiourstln"]
