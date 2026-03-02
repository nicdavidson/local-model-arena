# local-model-arena

Give a local LLM a spec. Let it build, test, and ship.

Point any [Ollama](https://ollama.com) model at a markdown file describing what you want built. The model writes code, runs it, sees the errors, fixes them, and keeps going until it declares done — or runs out of turns.

No hand-holding. No built-in test suites. The model has to figure out what to test and when it's satisfied, just like a developer would.

## How it works

```
You write a spec (.md) ──> Model reads it
                              │
                              ▼
                        Writes code files
                              │
                              ▼
                    Runs its own test command
                              │
                              ▼
                   Sees stdout/stderr/exit code
                              │
                     ┌────────┴────────┐
                     │                 │
                  Broken?           Works?
                     │                 │
                Fix & rerun      Declare DONE
```

The harness is a **dumb executor**. It extracts code files from the model's markdown output, runs whatever shell command the model asks for, and feeds back the raw results. The model decides what to test and when it's finished.

## Quickstart

### Prerequisites

- [Ollama](https://ollama.com) installed and running
- Python 3.10+
- `requests` (`pip install requests`)

### Pull a model

```bash
ollama pull qwen2.5-coder:7b
```

### Run it

```bash
python run.py --model qwen2.5-coder:7b --challenge examples/word-freq.md
```

That's it. The model builds a word frequency CLI tool, tests it, and iterates until it works.

### Options

```
--model         Ollama model name (required)
--challenge     Path to your markdown spec (required)
--max-turns     Max feedback iterations (default: 10)
--output        Where to put the generated code (default: runs/<name>/output/)
--runs-dir      Where to store run logs (default: ./runs/)
```

## Write your own challenge

A challenge is just a markdown file describing what you want built. Write it like you'd write a ticket for a developer:

```markdown
# My App

Build a Python script that does X.

## Requirements
- It should do A
- It should handle B
- Output format: ...

## File Structure
main.py
```

The model gets this as its prompt. It writes the code, tests it, and iterates. That's the whole interface.

Tips for good specs:
- Be specific about file names and structure
- Include example input/output so the model can self-test
- Mention the language and any required libraries
- Keep it to 2-3 files max — more files = more room for the model to get confused

## What you get

After a run, you'll find:

```
runs/<model>_<challenge>_<timestamp>/
  output/              # The generated code (the actual app)
  summary.json         # Token counts, timing, turn-by-turn stats
  conversation.json    # Full chat history (system + user + assistant)
  turn_1_response.md   # Raw model output per turn
  turn_1_tokens.jsonl  # Token-level streaming log
  ...
```

## Example challenges

- `examples/word-freq.md` — Word frequency CLI tool (small, good for quick tests)
- `examples/todo-api.md` — REST API with Flask + SQLite (medium complexity)
- `examples/markdown-converter.md` — Markdown to HTML converter, no dependencies (parser challenge)

## Comparing models

Run the same challenge against different models and compare:

```bash
python run.py --model qwen2.5-coder:3b --challenge examples/word-freq.md
python run.py --model qwen2.5-coder:7b --challenge examples/word-freq.md
python run.py --model codestral:22b --challenge examples/word-freq.md
```

Each run gets its own timestamped directory under `runs/`. Check `summary.json` for token counts, timing, and whether the model declared done.

## How the code extraction works

Models output markdown with code blocks like:

~~~
### app.py
```python
import flask
...
```
~~~

The harness parses these blocks, matches each one to a filename from the preceding header (or guesses from content — `import fastapi` → `app.py`, `<!DOCTYPE` → `index.html`), and writes them to the output directory. No magic, just regex.

## Environment variables

- `OLLAMA_API` — Ollama API URL (default: `http://localhost:11434`)

## License

MIT
