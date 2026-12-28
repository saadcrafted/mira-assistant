"""Mira: start here. Run with:  python main.py"""

import asyncio
import logging

from mira import config
from mira.app import create_agent, create_registry, terminal_confirm
from mira.logging_setup import setup_logging
from mira.prompts import build_system_prompt
from mira.voice import run_voice

log = logging.getLogger("mira.main")


def text_mode(agent):
    print("Text mode. Type 'quit' to go back to the menu.\n")

    while True:
        try:
            user_input = input("Ask Mira:\n").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            break

        if user_input.lower() in ("quit", "end", "exit"):
            break

        if not user_input:
            continue

        try:
            print(f"MIRA:\n{agent.run_turn(user_input)}\n")
        except Exception as error:
            log.exception("text mode error")
            print(f"Something went wrong: {error}\n")

        print("_" * 70)


def voice_mode(registry):
    try:
        asyncio.run(
            run_voice(
                registry,
                build_system_prompt(config.USER_NAME),
                terminal_confirm,
            )
        )
    except KeyboardInterrupt:
        print("\nVoice mode stopped.")
    except Exception as error:
        log.exception("voice mode error")
        print(f"\nVoice error: {error}")


def main():
    setup_logging()
    registry = create_registry()
    agent = create_agent(registry)

    print("Welcome to Mira!")

    while True:
        print("\n1. Text")
        print("2. Voice")
        print("3. Quit")

        try:
            choice = input("Choose: ").strip()
        except (EOFError, KeyboardInterrupt):
            break

        if choice == "1":
            text_mode(agent)
        elif choice == "2":
            voice_mode(registry)
        elif choice == "3":
            break
        else:
            print("Please choose 1, 2, or 3.")

    print("Goodbye!")


if __name__ == "__main__":
    main()
