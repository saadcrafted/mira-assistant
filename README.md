# Mira: an AI assistant that asks before it acts

Mira is a Python AI assistant you can talk to by **text** or by **voice** (Gemini Live). She can check the weather, search the web, read and send Gmail, work with a Google Sheet and remember things you ask her to remember.

Most assistant demos stop at "it works". Mira is built to be **safe and testable**:

- **She asks before risky actions.** Sending an email, adding, changing or deleting spreadsheet data all pause and show you exactly what will happen. The default answer is no.
- **She treats outside text as data, not orders.** Emails, web results and sheet contents are wrapped in untrusted markers, so a malicious email cannot give her instructions.
- **A broken tool cannot break the chat.** Errors go back to the AI as plain text, and a failed turn is rolled back.
- **102 automated tests, and none need an API key.** Gemini, Gmail, Sheets and the memory database are all replaced by fakes in the tests.

## How it works

```mermaid
flowchart LR
    U[You: text or voice] --> A[Agent loop]
    A <--> L[Gemini]
    A --> R[Tool registry]
    R --> S{Risky tool?}
    S -- yes --> C[Ask you: yes / no]
    C -- yes --> T
    C -- no --> D[Cancelled]
    S -- no --> T[Run the tool]
    T --> W[Weather]
    T --> G[Web search]
    T --> E[Gmail]
    T --> H[Google Sheets]
    T --> M[Memory]
```

The AI never runs anything itself. It asks for a tool, the **registry** checks the rules and runs it, and the result goes back to the AI, which writes the answer. Text mode and voice mode use the same agent core and the same tools, so the safety rules apply to both.

## What Mira can do

| Tool | What it does | Asks first? |
|---|---|---|
| Time | Current time and date | No |
| Weather | Current weather for any city | No |
| Web search | Searches the web (Tavily) | No |
| Gmail: read | Reads your latest emails (1 to 5) | No |
| Gmail: send | Sends an email | **Yes** |
| Sheet: read / search | Reads or searches your Google Sheet | No |
| Sheet: add / update / delete | Changes your Google Sheet | **Yes** |
| Memory | Saves and recalls facts you ask her to remember | No |

Deleting a row only works when exactly one row matches. If several match, nothing is deleted and Mira asks you to be more specific.

## Project layout

```
main.py                 start here (menu: text, voice, quit)
mira/
  config.py             all settings, read from .env
  agent.py              the ask-tool-answer loop
  llm.py                Gemini adapter
  safety.py             untrusted-text wrapper and history trimming
  prompts.py            Mira's instructions
  memory.py             ChromaDB wrapper
  voice.py              Gemini Live voice mode
  logging_setup.py      log file (never records secrets)
  tools/
    base.py             Tool and ToolRegistry (approval rules live here)
    weather.py search.py sheets.py gmail.py time_tool.py memory_tools.py
tests/                  102 tests with fakes
```

Adding a tool means writing one function and one `Tool(...)` entry. The menu shown to the AI and the voice settings are built from it automatically.

## Setup

1. Python 3.10 or newer. Create and activate a virtual environment, then:
   ```
   pip install -r requirements.txt
   ```
2. Copy `.env.example` to `.env` and fill in your keys (Gemini, Tavily, WeatherSource).
3. For Google Sheets, put your service account file in the project folder as `service_account.json` and share your sheet with that account's email. For Gmail, put `client_secret.json` there. A browser window opens the first time to sign in.
4. Run:
   ```
   python main.py
   ```

Never commit `.env`, `service_account.json`, `client_secret.json`, `token.json` or `mira_memory/`. The included `.gitignore` already excludes them.

## Tests

```
pytest
```

The tests cover the tool registry and approval rules, the agent loop (chained tools, round limit, rollback on failure), email and sheet handling, memory, and an end-to-end scenario where a malicious email tries to make Mira send mail.

## Honest limits

- Wrapping outside text and asking for approval greatly reduce prompt-injection risk, but no wrapper is a guarantee. **The approval step is the real safeguard.**
- Approval prompts appear in the terminal, including in voice mode.
- Live Gemini, Gmail, Sheets and microphone code is checked by hand, not by the automated tests.

## About

Built by [SaadCrafted](https://github.com/saadcrafted).

Developed by SaadCrafted · © 2026 Saad
