"""Tool and ToolRegistry: every Mira tool is described once, here."""

import logging
from dataclasses import dataclass, field
from typing import Callable, Optional

log = logging.getLogger(__name__)

DECLINED_MESSAGE = "The user did not approve this action, so nothing was done."


def empty_parameters():
    return {"type": "object", "properties": {}, "required": []}


@dataclass
class Tool:
    name: str
    description: str
    func: Callable
    parameters: dict = field(default_factory=empty_parameters)
    risky: bool = False                  # risky tools need the user's approval
    describe: Optional[Callable] = None  # builds the text shown when asking

    def confirmation_text(self, arguments):
        try:
            if self.describe:
                return self.describe(**arguments)
        except Exception:
            pass

        shown = ", ".join(f"{key}={value!r}" for key, value in arguments.items())
        return f"{self.name}({shown})"


class ToolRegistry:

    def __init__(self):
        self._tools = {}

    def register(self, tool):
        if tool.name in self._tools:
            raise ValueError(f"Tool already registered: {tool.name}")
        self._tools[tool.name] = tool

    def get(self, name):
        return self._tools.get(name)

    def names(self):
        return list(self._tools)

    def risky_names(self):
        return [tool.name for tool in self._tools.values() if tool.risky]

    def schema(self):
        """The menu shown to Gemini, built from the tools themselves."""
        return [
            {
                "type": "function",
                "function": {
                    "name": tool.name,
                    "description": tool.description,
                    "parameters": tool.parameters,
                },
            }
            for tool in self._tools.values()
        ]

    def run(self, name, arguments, confirm=None):
        """Run a tool and always return text. Tool failures never raise."""
        tool = self.get(name)

        if tool is None:
            return f"Error: unknown tool '{name}'."

        if not isinstance(arguments, dict):
            return "Error: tool arguments must be an object."

        # Log argument NAMES only, so private values never reach the log file.
        log.info("tool requested: %s args=%s", name, sorted(arguments))

        if tool.risky:
            approved = bool(confirm) and confirm(tool.confirmation_text(arguments))

            if not approved:
                log.info("tool declined: %s", name)
                return DECLINED_MESSAGE

        try:
            result = tool.func(**arguments)
        except Exception as error:
            log.warning("tool failed: %s (%s)", name, error)
            return f"Error: {error}"

        log.info("tool finished: %s", name)
        return str(result)
