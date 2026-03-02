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

That's it. The model builds a word frequency CLI tool, tests it, and iterates until it works (or runs out of turns).

## Single run

`run.py` runs one model against one challenge.

```
python run.py --model <ollama-model> --challenge <spec.md> [options]

Options:
  --max-turns N    Max feedback iterations (default: 10)
  --output DIR     Where to write generated code (default: runs/<name>/output/)
  --runs-dir DIR   Where to store run logs (default: ./runs/)
```

## Hackathon mode

`hackathon.py` runs multiple models against multiple challenges — a full head-to-head comparison.

### With a config file

Create a `hackathon.json`:

```json
{
  "models": [
    {"name": "qwen2.5-coder:3b",  "label": "Qwen2.5 3B",  "type": "dense"},
    {"name": "qwen2.5-coder:7b",  "label": "Qwen2.5 7B",  "type": "dense"},
    {"name": "codestral:22b",      "label": "Codestral 22B", "type": "dense"}
  ],
  "challenges": [
    {"file": "examples/word-freq.md",          "label": "Word Freq",    "max_turns": 8},
    {"file": "examples/todo-api.md",           "label": "Todo API",     "max_turns": 12},
    {"file": "examples/markdown-converter.md", "label": "MD Converter", "max_turns": 10}
  ]
}
```

```bash
python hackathon.py --config hackathon.json
```

### With CLI args

```bash
python hackathon.py \
  --models qwen2.5-coder:7b codestral:22b \
  --challenges examples/word-freq.md examples/todo-api.md
```

### Filtering and dry run

```bash
# Only run specific models from a config
python hackathon.py --config hackathon.json --only-models 7b codestral

# Preview what would run without running it
python hackathon.py --config hackathon.json --dry-run
```

## Compare results

After a hackathon run, `compare.py` builds a leaderboard:

```bash
python compare.py                        # Latest hackathon results
python compare.py --all                  # All individual runs
python compare.py --challenge word-freq  # Filter by challenge
```

Output:

```
=========================================================================================
  CHALLENGE: word-freq.md
=========================================================================================
   #  Model                          Done  Turns   Tokens     Time   Tok/s
  --  ------------------------------ ---- -------  -------- -------- -------
   1  Codestral 22B                   YES    3/8      4521    82.3s   54.93
   2  Qwen2.5 7B                      YES    5/8      6230    45.1s  138.14
   3  Qwen2.5 3B                       NO    8/8      2144    34.4s   62.42

  2/3 completed
```

Ranked by: completed first, then fewest turns, then fewest tokens.

## What gets logged

Every run creates a timestamped directory:

```
runs/<model>_<challenge>_<timestamp>/
  output/              # The generated code (the actual app)
  summary.json         # Token counts, timing, turn-by-turn stats
  conversation.json    # Full chat history
  turn_1_response.md   # Raw model output per turn
  turn_1_tokens.jsonl  # Token-level streaming log with timestamps
  ...
```

`summary.json` tracks per-turn:
- Token count and generation speed (tok/s)
- Time to first token (TTFT)
- Files extracted
- Commands run and exit codes
- Whether the model declared DONE

Hackathon runs also save a master `hackathon_<timestamp>.json` with all results and the config used.

## Example challenges

- `examples/word-freq.md` — Word frequency CLI tool (small, good for quick tests)
- `examples/todo-api.md` — REST API with Flask + SQLite (medium complexity)
- `examples/markdown-converter.md` — Markdown to HTML converter, no dependencies (parser challenge)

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

Tips:
- Be specific about file names and structure
- Include example input/output so the model can self-test
- Mention the language and any required libraries
- Keep it to 2-3 files max — more files = more room for the model to get confused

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
