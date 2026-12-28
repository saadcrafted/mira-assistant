"""Puts the pieces together for the real, running Mira."""

from . import config
from .agent import Agent
from .llm import GeminiLLM
from .memory import MemoryStore
from .prompts import build_system_prompt
from .tools import build_registry


def terminal_confirm(description):
    """Ask the user in the terminal before a risky action. Default is no."""
    print("\nMira wants to do this:")
    print(description)

    try:
        answer = input("Allow? (yes/no): ")
    except EOFError:
        return False

    return answer.strip().lower() in ("y", "yes")


def create_registry():
    return build_registry(MemoryStore())


def create_agent(registry):
    return Agent(
        llm=GeminiLLM(),
        registry=registry,
        system_prompt=build_system_prompt(config.USER_NAME),
        confirm=terminal_confirm,
    )
