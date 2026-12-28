"""All of Mira's tools, collected into one registry."""

from . import gmail, search, sheets, time_tool, weather
from .base import Tool, ToolRegistry
from .memory_tools import make_memory_tools


def build_registry(memory_store):
    registry = ToolRegistry()

    tool_groups = [
        time_tool.TOOLS,
        weather.TOOLS,
        search.TOOLS,
        sheets.TOOLS,
        gmail.TOOLS,
        make_memory_tools(memory_store),
    ]

    for group in tool_groups:
        for tool in group:
            registry.register(tool)

    return registry


__all__ = ["Tool", "ToolRegistry", "build_registry"]
