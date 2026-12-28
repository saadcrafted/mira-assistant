"""The agent: one brain loop shared by every way of talking to Mira."""

import json
import logging
from dataclasses import dataclass, field

from . import config
from .safety import trim_history

log = logging.getLogger(__name__)


@dataclass
class ToolCall:
    id: str
    name: str
    arguments: str  # raw JSON text, exactly as the model wrote it
    # Extra data Gemini attaches to a tool request (its "thought signature").
    # It must be sent back unchanged, or Gemini rejects the next request.
    extra: dict = None


@dataclass
class LLMReply:
    content: str = ""
    tool_calls: list = field(default_factory=list)


class Agent:
    """Keeps the chat history and runs the ask-tool-answer loop.

    `llm` is anything with complete(messages, tools) -> LLMReply, so tests can
    pass a fake instead of the real Gemini.
    """

    def __init__(
        self,
        llm,
        registry,
        system_prompt,
        confirm=None,
        max_rounds=config.MAX_TOOL_ROUNDS,
        history_limit=config.HISTORY_LIMIT,
    ):
        self.llm = llm
        self.registry = registry
        self.confirm = confirm
        self.max_rounds = max_rounds
        self.history_limit = history_limit
        self.history = [{"role": "system", "content": system_prompt}]

    def run_turn(self, user_text):
        """Handle one user message and return Mira's final text answer."""
        self.history.append({"role": "user", "content": user_text})
        self.history[:] = trim_history(self.history, self.history_limit)
        checkpoint = len(self.history) - 1  # just before the user message

        try:
            return self._loop()
        except Exception:
            # Undo this turn so the history never holds half a conversation.
            del self.history[checkpoint:]
            raise

    def _loop(self):
        tools = self.registry.schema()

        for _ in range(self.max_rounds):
            reply = self.llm.complete(self.history, tools)

            if not reply.tool_calls:
                return self._finish(reply)

            self.history.append(self._assistant_message(reply))

            for call in reply.tool_calls:
                result = self._execute(call)
                self.history.append(
                    {
                        "role": "tool",
                        "tool_call_id": call.id,
                        "name": call.name,
                        "content": result,
                    }
                )

        # Too many rounds: ask for a final answer with tools switched off.
        log.warning("tool round limit reached (%s)", self.max_rounds)
        return self._finish(self.llm.complete(self.history, None))

    def _finish(self, reply):
        text = reply.content or "I don't have an answer for that."
        self.history.append({"role": "assistant", "content": text})
        return text

    @staticmethod
    def _assistant_message(reply):
        tool_calls = []

        for call in reply.tool_calls:
            item = {
                "id": call.id,
                "type": "function",
                "function": {"name": call.name, "arguments": call.arguments},
            }

            if call.extra:
                item["extra_content"] = call.extra

            tool_calls.append(item)

        return {
            "role": "assistant",
            "content": reply.content or None,
            "tool_calls": tool_calls,
        }

    def _execute(self, call):
        try:
            arguments = json.loads(call.arguments) if call.arguments else {}
        except json.JSONDecodeError:
            return "Error: the tool arguments were not valid JSON."

        return self.registry.run(call.name, arguments, confirm=self.confirm)
