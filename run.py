#!/usr/bin/env python3
"""
local-model-arena — Give a local LLM a spec and let it build, test, and ship.

Point any Ollama model at a markdown challenge spec. The model writes code,
tests it, sees the output, fixes bugs, and declares done — like a developer,
not a one-shot generator.

Usage:
    python run.py --model qwen2.5-coder:7b --challenge challenge.md
    python run.py --model codestral:22b --challenge examples/word-freq.md --max-turns 15
    python run.py --model deepseek-coder-v2:16b --challenge spec.md --output ./my-app
"""

import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path


OLLAMA_API = os.environ.get("OLLAMA_API", "http://localhost:11434")


# ---------------------------------------------------------------------------
# Ollama chat (streaming)
# ---------------------------------------------------------------------------

def ollama_chat(model: str, messages: list[dict], log_dir: Path, turn: int) -> dict:
    """Send a chat request, stream response, return text + stats."""
    import requests

    stats = {"start": time.time(), "tokens": 0, "first_token": None}

    resp = requests.post(
        f"{OLLAMA_API}/api/chat",
        json={
            "model": model,
            "messages": messages,
            "stream": True,
            "options": {"num_ctx": 32768, "temperature": 0.3, "num_predict": 16384},
        },
        stream=True,
        timeout=600,
    )
    resp.raise_for_status()

    text = ""
    thinking_text = ""
    stats["thinking_tokens"] = 0
    log_path = log_dir / f"turn_{turn}_tokens.jsonl"
    with open(log_path, "w") as f:
        for line in resp.iter_lines():
            if not line:
                continue
            chunk = json.loads(line)
            msg = chunk.get("message", {})

            # Handle thinking tokens (Qwen3.5, reasoning models)
            thinking = msg.get("thinking", "")
            if thinking:
                now = time.time()
                stats["thinking_tokens"] += 1
                if stats["first_token"] is None:
                    stats["first_token"] = now
                    stats["ttft"] = round(now - stats["start"], 3)
                f.write(json.dumps({"ts": now, "t": thinking, "thinking": True}) + "\n")
                thinking_text += thinking
                total = stats["tokens"] + stats["thinking_tokens"]
                if total % 500 == 0:
                    elapsed = now - stats["start"]
                    tps = total / elapsed if elapsed else 0
                    print(f"    ... {total} tokens ({tps:.1f} tok/s, thinking)")
                continue

            token = msg.get("content", "")
            if not token:
                if chunk.get("done"):
                    stats["ollama"] = {
                        k: v for k, v in chunk.items()
                        if k not in ("message", "done", "model", "done_reason")
                    }
                continue

            now = time.time()
            stats["tokens"] += 1
            if stats["first_token"] is None:
                stats["first_token"] = now
                stats["ttft"] = round(now - stats["start"], 3)

            f.write(json.dumps({"ts": now, "t": token}) + "\n")
            text += token

            total = stats["tokens"] + stats["thinking_tokens"]
            if stats["tokens"] % 500 == 0:
                elapsed = now - stats["start"]
                tps = total / elapsed if elapsed else 0
                print(f"    ... {stats['tokens']} output tokens ({tps:.1f} tok/s)")

    end = time.time()
    stats["end"] = end
    stats["time_s"] = round(end - stats["start"], 2)
    total_tokens = stats["tokens"] + stats["thinking_tokens"]
    if stats["time_s"] > 0:
        stats["tok_s"] = round(total_tokens / stats["time_s"], 2)

    if stats["thinking_tokens"] > 0:
        print(f"    ({stats['thinking_tokens']} thinking + {stats['tokens']} output tokens)")

    return {"text": text, "thinking": thinking_text, "stats": stats}


# ---------------------------------------------------------------------------
# File extraction — the core trick
# ---------------------------------------------------------------------------

def extract_files(response: str, output_dir: Path) -> list[dict]:
    """
    Parse markdown code blocks out of model output and write them as files.

    The model writes responses like:
        ### app.py
        ```python
        import flask
        ...
        ```

    This function finds those patterns, figures out the filename from headers
    or content heuristics, and writes the files to output_dir.
    """
    output_dir.mkdir(parents=True, exist_ok=True)

    # Find filename references: "### app.py", "File: app.py", "`app.py`"
    file_re = re.compile(
        r"(?:#{1,4}\s+|[Ff]ile:\s*|`)`?(\S+\.(?:py|html|js|css|md|json|toml|yaml|yml|sql|txt|sh|cfg|ini|env))`?\s*$",
        re.MULTILINE,
    )
    fn_positions = [(m.start(), m.group(1)) for m in file_re.finditer(response)]

    # Find all code blocks (skip bash/shell blocks — those are run commands, not files)
    code_blocks = []
    for m in re.finditer(r"```(\w*)\s*\n(.*?)```", response, re.DOTALL):
        lang = m.group(1).lower()
        if lang in ("bash", "shell", "sh", "console", ""):
            # Empty lang could be anything — only skip if it looks like a shell command
            content = m.group(2).strip()
            if lang in ("bash", "shell", "sh", "console"):
                continue
            if lang == "" and content.count("\n") == 0:
                continue  # Single-line unlabeled block, probably a command
        code_blocks.append((m.start(), m.group(2)))

    # Match each code block to the nearest preceding filename
    extracted = {}
    for block_pos, code in code_blocks:
        best_name = None
        best_dist = float("inf")
        for fn_pos, fn_name in fn_positions:
            if fn_pos < block_pos:
                dist = block_pos - fn_pos
                if dist < best_dist and dist < 500:
                    best_dist = dist
                    best_name = fn_name

        # Fallback: guess from content
        if not best_name:
            if code.strip().startswith("<!DOCTYPE") or code.strip().startswith("<html"):
                best_name = "index.html"
            elif "from fastapi" in code or "import uvicorn" in code:
                best_name = "app.py"
            elif code.strip().startswith("#!/") and "python" in code.split("\n")[0]:
                best_name = "main.py"
            elif "import " in code or "def " in code or "class " in code:
                best_name = "main.py"
            else:
                best_name = f"file_{len(extracted) + 1}.txt"

        # Deduplicate names
        name = best_name
        counter = 2
        while name in extracted:
            stem, ext = os.path.splitext(best_name)
            name = f"{stem}_{counter}{ext}"
            counter += 1

        extracted[name] = code

    # Write files
    files = []
    for name, code in extracted.items():
        clean = code.rstrip() + "\n"
        filepath = output_dir / name
        filepath.parent.mkdir(parents=True, exist_ok=True)
        filepath.write_text(clean, encoding="utf-8")
        files.append({"name": name, "path": str(filepath), "lines": len(clean.splitlines())})
        print(f"    -> {name} ({len(clean.splitlines())} lines)")

    return files


# ---------------------------------------------------------------------------
# Command execution — dumb executor
# ---------------------------------------------------------------------------

def run_command(cmd: str, cwd: Path, timeout: int = 60) -> dict:
    """Run a shell command and return raw results. No interpretation."""
    # Normalize python -> python3 (many systems lack bare 'python')
    cmd = re.sub(r"\bpython\b(?!3)", "python3", cmd)

    # Fix pip on externally-managed environments (Ubuntu 23.04+, etc.)
    if re.match(r"^\s*pip3?\s+install\b", cmd) and "--break-system-packages" not in cmd:
        cmd = cmd.rstrip() + " --break-system-packages"

    env = os.environ.copy()
    env["PYTHONDONTWRITEBYTECODE"] = "1"

    try:
        proc = subprocess.run(
            cmd, shell=True, cwd=str(cwd),
            capture_output=True, timeout=timeout, env=env,
        )
        return {
            "exit_code": proc.returncode,
            "stdout": proc.stdout.decode(errors="replace")[-4000:],
            "stderr": proc.stderr.decode(errors="replace")[-4000:],
        }
    except subprocess.TimeoutExpired:
        return {
            "exit_code": -1,
            "stdout": "",
            "stderr": f"Command timed out after {timeout}s",
        }


def find_run_command(response: str) -> str | None:
    """Look for a RUN: directive or the first runnable bash block."""
    m = re.search(r"^RUN:\s*(.+)$", response, re.MULTILINE)
    if m:
        return m.group(1).strip()

    # Grab the first bash block that has a runnable command
    for block in re.findall(r"```(?:bash|shell|sh)\s*\n(.+?)\n```", response, re.DOTALL):
        lines = [l.strip() for l in block.strip().split("\n")
                 if l.strip() and not l.strip().startswith("#")]
        if lines:
            return lines[0]

    return None


def is_done(response: str) -> bool:
    """Check if the model declared DONE."""
    # Strict: DONE on its own line
    if re.search(r"^DONE\b", response, re.MULTILINE):
        return True
    # Relaxed: common variations models use
    lower = response.lower()
    done_phrases = [
        "the implementation is complete",
        "the code is complete",
        "all tests pass",
        "everything works as expected",
        "all requirements are met",
        "implementation complete",
    ]
    # Only trigger if it's near the end of the response (last 500 chars)
    tail = lower[-500:]
    return any(phrase in tail for phrase in done_phrases)


# ---------------------------------------------------------------------------
# System prompt
# ---------------------------------------------------------------------------

SYSTEM_PROMPT = """\
You are a software developer in a coding challenge. You will receive a \
specification and must implement it.

WORKFLOW:
1. Write the code. Output complete files with headers like ### filename.py \
followed by code blocks.
2. After your code, include a line:
   RUN: <command>
   For example: RUN: python main.py --help
   Or: RUN: echo 'hello world' | python main.py
3. I will run your command and show you stdout, stderr, and exit code.
4. Review the output. If something is wrong, fix the code and give me a \
new RUN: command. Output the COMPLETE file again — no partial snippets.
5. When everything works, write DONE on its own line.

You may run multiple test commands across turns. You decide what to test \
and when you're satisfied. Do not assume anything works — test it.

IMPORTANT RULES:
- Always output COMPLETE files. Never abbreviate with '...' or \
'# rest of code'. Every file must be copy-paste ready.
- Commands have a 60 second timeout. If you need to start a server, \
start it in the background and test it in one command, e.g.:
  RUN: python app.py & sleep 2 && curl -s http://localhost:8000/api/health && kill %1
- You can install packages with pip if needed. e.g.: RUN: pip install flask
- When your code works and all tests pass, you MUST write DONE on its own line.\
"""


# ---------------------------------------------------------------------------
# Main loop
# ---------------------------------------------------------------------------

def run(model: str, challenge_path: str, max_turns: int = 10,
        output_dir: str | None = None, runs_dir: str | None = None) -> dict:
    """Run the agent loop: generate -> extract -> run -> feedback -> repeat."""

    challenge = Path(challenge_path)
    if not challenge.exists():
        print(f"Error: challenge file not found: {challenge}")
        sys.exit(1)

    spec = challenge.read_text(encoding="utf-8")

    # Set up directories
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    clean_model = model.replace("/", "_").replace(":", "_")
    run_name = f"{clean_model}_{challenge.stem}_{ts}"

    base_dir = Path(runs_dir) if runs_dir else Path.cwd() / "runs"
    run_dir = base_dir / run_name
    run_dir.mkdir(parents=True, exist_ok=True)

    app_dir = Path(output_dir) if output_dir else run_dir / "output"

    print(f"\n{'=' * 60}")
    print(f"  Model:     {model}")
    print(f"  Challenge: {challenge.name}")
    print(f"  Max turns: {max_turns}")
    print(f"  Output:    {app_dir}")
    print(f"  Run log:   {run_dir}")
    print(f"{'=' * 60}\n")

    messages = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": f"Here is the specification:\n\n{spec}\n\nBuild it. Output the complete file(s) and a RUN: command to test."},
    ]

    run_start = time.time()
    turns = []
    done = False
    last_cmd_hash = None  # For loop detection

    for turn_num in range(1, max_turns + 1):
        print(f"\n--- Turn {turn_num}/{max_turns} ---")

        # Generate
        result = ollama_chat(model, messages, run_dir, turn_num)
        tok = result["stats"]["tokens"]
        thinking_tok = result["stats"].get("thinking_tokens", 0)
        t = result["stats"]["time_s"]
        tps = result["stats"].get("tok_s", 0)
        tok_label = f"{tok}" if not thinking_tok else f"{tok}+{thinking_tok}t"
        print(f"  {tok_label} tokens in {t}s ({tps} tok/s)")

        # Save response
        (run_dir / f"turn_{turn_num}_response.md").write_text(result["text"], encoding="utf-8")
        messages.append({"role": "assistant", "content": result["text"]})

        # Extract files (wipe on turn 1 only)
        if turn_num == 1 and app_dir.exists():
            shutil.rmtree(app_dir)
        files = extract_files(result["text"], app_dir)

        turn_data = {
            "turn": turn_num, "tokens": tok, "thinking_tokens": thinking_tok,
            "time_s": t, "tok_s": tps,
            "files": len(files), "commands": [], "done": False,
        }

        if not files:
            print("  No files extracted")
            messages.append({"role": "user", "content": (
                "I didn't find any code files in your response. Output complete files "
                "with headers like ### filename.py followed by code blocks, then a "
                "RUN: command to test."
            )})
            turns.append(turn_data)
            continue

        # Check for DONE
        if is_done(result["text"]):
            print(f"  Model declared DONE")
            turn_data["done"] = True
            done = True
            turns.append(turn_data)
            break

        # Find and run command
        cmd = find_run_command(result["text"])
        if not cmd:
            messages.append({"role": "user", "content": (
                "Files extracted. Now tell me how to test — include a RUN: command.\n"
                "For example: RUN: python main.py --help"
            )})
            turns.append(turn_data)
            continue

        print(f"  Running: {cmd}")
        result_cmd = run_command(cmd, app_dir)
        turn_data["commands"].append({
            "cmd": cmd, "exit_code": result_cmd["exit_code"],
        })

        # Loop detection — if same command produces same output, nudge the model
        cmd_hash = hashlib.md5(
            f"{cmd}:{result_cmd['exit_code']}:{result_cmd['stdout'][:500]}".encode()
        ).hexdigest()
        is_loop = (cmd_hash == last_cmd_hash)
        last_cmd_hash = cmd_hash

        # Build raw feedback
        parts = [f"Command: {cmd}", f"Exit code: {result_cmd['exit_code']}"]
        if result_cmd["stdout"]:
            parts.append(f"STDOUT:\n```\n{result_cmd['stdout']}\n```")
        else:
            parts.append("STDOUT: (empty)")
        if result_cmd["stderr"]:
            parts.append(f"STDERR:\n```\n{result_cmd['stderr']}\n```")
        else:
            parts.append("STDERR: (empty)")

        feedback = "\n\n".join(parts)
        if is_loop:
            print("  ** Loop detected — same command, same output **")
            feedback += (
                "\n\nWARNING: You ran the same command and got the same result as last time. "
                "You are stuck in a loop. Try a DIFFERENT approach:\n"
                "- If exit code is 0 and output looks correct, write DONE\n"
                "- If something is wrong, change the code AND try a different test command\n"
                "- Do NOT repeat the same command expecting different results"
            )
        else:
            feedback += (
                "\n\nReview the output. If everything looks correct, write DONE. "
                "If something needs fixing, output the corrected complete file(s) "
                "and a new RUN: command."
            )

        print(f"  Exit code: {result_cmd['exit_code']}")
        if result_cmd["stdout"]:
            print(f"  stdout: {result_cmd['stdout'][:200].replace(chr(10), ' ')}")
        if result_cmd["stderr"]:
            print(f"  stderr: {result_cmd['stderr'][:200].replace(chr(10), ' ')}")

        messages.append({"role": "user", "content": feedback})
        turns.append(turn_data)

    # Summary
    elapsed = round(time.time() - run_start, 2)
    total_tok = sum(t["tokens"] for t in turns)
    total_thinking = sum(t.get("thinking_tokens", 0) for t in turns)

    summary = {
        "model": model,
        "challenge": challenge.name,
        "run_name": run_name,
        "max_turns": max_turns,
        "turns_used": len(turns),
        "done": done,
        "total_tokens": total_tok,
        "total_thinking_tokens": total_thinking,
        "total_time_s": elapsed,
        "avg_tok_s": round((total_tok + total_thinking) / elapsed, 2) if elapsed else 0,
        "turns": turns,
    }

    (run_dir / "summary.json").write_text(json.dumps(summary, indent=2))
    (run_dir / "conversation.json").write_text(json.dumps(messages, indent=2))

    print(f"\n{'=' * 60}")
    print(f"  RESULTS")
    print(f"{'=' * 60}")
    print(f"  Model:      {model}")
    print(f"  Challenge:  {challenge.name}")
    print(f"  Done:       {'YES' if done else 'NO'}")
    print(f"  Turns:      {len(turns)}/{max_turns}")
    tok_str = f"{total_tok}" if not total_thinking else f"{total_tok} + {total_thinking} thinking"
    print(f"  Tokens:     {tok_str}")
    print(f"  Time:       {elapsed}s")
    for t in turns:
        d = " [DONE]" if t.get("done") else ""
        tt = t.get("thinking_tokens", 0)
        tl = f"{t['tokens']}" if not tt else f"{t['tokens']}+{tt}t"
        print(f"    Turn {t['turn']}: {tl} tok, {t['time_s']}s, "
              f"{t['files']} files, {len(t['commands'])} cmds{d}")
    print(f"\n  Output: {app_dir}")
    print(f"  Log:    {run_dir}")
    print(f"{'=' * 60}\n")

    return summary


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def main():
    p = argparse.ArgumentParser(
        description="local-model-arena: Give a local LLM a spec, let it build and test.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""\
examples:
  python run.py --model qwen2.5-coder:7b --challenge examples/word-freq.md
  python run.py --model codestral:22b --challenge my-app-spec.md --max-turns 15
  python run.py --model deepseek-coder-v2:16b --challenge spec.md --output ./build"""
    )
    p.add_argument("--model", required=True, help="Ollama model name (e.g. qwen2.5-coder:7b)")
    p.add_argument("--challenge", required=True, help="Path to markdown challenge spec")
    p.add_argument("--max-turns", type=int, default=10, help="Max feedback iterations (default: 10)")
    p.add_argument("--output", help="Output directory for generated code (default: runs/<name>/output)")
    p.add_argument("--runs-dir", help="Base directory for run logs (default: ./runs)")
    args = p.parse_args()

    summary = run(args.model, args.challenge, args.max_turns, args.output, args.runs_dir)

    # Exit 0 if model declared done, 1 if it ran out of turns
    sys.exit(0 if summary["done"] else 1)


if __name__ == "__main__":
    main()
