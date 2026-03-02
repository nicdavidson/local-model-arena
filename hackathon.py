#!/usr/bin/env python3
"""
Run multiple models against multiple challenges — a local model hackathon.

Reads a hackathon config (JSON or YAML) or uses CLI args to define which
models run against which challenges. Runs them sequentially (one GPU) and
saves a master results file.

Usage:
    # Config file approach
    python hackathon.py --config hackathon.json

    # CLI approach — all combinations of models x challenges
    python hackathon.py --models qwen2.5-coder:3b qwen2.5-coder:7b \\
                        --challenges examples/word-freq.md examples/todo-api.md

    # Filter and preview
    python hackathon.py --config hackathon.json --only-models 3b 7b --dry-run

Example config (hackathon.json):
    {
      "models": [
        {"name": "qwen2.5-coder:7b", "label": "Qwen2.5 7B"},
        {"name": "codestral:22b", "label": "Codestral 22B"}
      ],
      "challenges": [
        {"file": "examples/word-freq.md", "max_turns": 8},
        {"file": "examples/todo-api.md", "max_turns": 12}
      ]
    }
"""

import argparse
import json
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

RUNNER = Path(__file__).parent / "run.py"
DEFAULT_RUNS_DIR = Path.cwd() / "runs"


def load_config(config_path: str) -> dict:
    """Load hackathon config from JSON file."""
    path = Path(config_path)
    if not path.exists():
        print(f"Error: config file not found: {path}")
        sys.exit(1)
    return json.loads(path.read_text())


def build_config_from_args(models: list[str], challenges: list[str],
                           max_turns: int) -> dict:
    """Build a config dict from CLI arguments."""
    return {
        "models": [{"name": m, "label": m} for m in models],
        "challenges": [{"file": c, "max_turns": max_turns} for c in challenges],
    }


def run_single(model: str, challenge_path: Path, max_turns: int,
               runs_dir: Path) -> dict:
    """Run a single model against a single challenge via run.py."""
    cmd = [
        sys.executable, str(RUNNER),
        "--model", model,
        "--challenge", str(challenge_path),
        "--max-turns", str(max_turns),
        "--runs-dir", str(runs_dir),
    ]

    start = time.time()
    proc = subprocess.run(cmd, timeout=3600)  # 1hr max per run
    elapsed = round(time.time() - start, 1)

    # Find the most recent summary.json for this model+challenge
    pattern = f"{model.replace('/', '_').replace(':', '_')}_{challenge_path.stem}_*"
    matches = sorted(
        runs_dir.glob(f"{pattern}/summary.json"),
        key=lambda p: p.stat().st_mtime,
    )

    if matches:
        summary = json.loads(matches[-1].read_text())
        summary["wall_time_s"] = elapsed
        summary["exit_code"] = proc.returncode
        return summary

    return {
        "model": model,
        "challenge": challenge_path.name,
        "error": "No summary.json found",
        "wall_time_s": elapsed,
        "exit_code": proc.returncode,
    }


def print_summary_table(results: list[dict], elapsed: float, master_path: Path):
    """Print the final summary table."""
    print(f"\n{'=' * 90}")
    print(f"  HACKATHON COMPLETE — {elapsed}s total")
    print(f"{'=' * 90}")
    print(f"  {'Model':<30} {'Challenge':<25} {'Done':>4} {'Turns':>7} "
          f"{'Tokens':>8} {'Time':>8} {'Tok/s':>7}")
    print(f"  {'-'*30} {'-'*25} {'-'*4} {'-'*7} {'-'*8} {'-'*8} {'-'*7}")

    for r in results:
        if "error" in r and r["error"] != "No summary.json found":
            label = r.get("model_info", {}).get("label", r.get("model", "?"))
            print(f"  {label:<30} {r.get('challenge', '?'):<25} ERROR: {r['error']}")
            continue

        label = r.get("model_info", {}).get("label", r.get("model", "?"))
        ch = r.get("challenge", "?")
        done = "YES" if r.get("done") else "NO"
        turns = f"{r.get('turns_used', 0)}/{r.get('max_turns', 0)}"
        tokens = r.get("total_tokens", 0)
        time_s = r.get("total_time_s", 0)
        tok_s = r.get("avg_tok_s", 0)

        print(f"  {label:<30} {ch:<25} {done:>4} {turns:>7} "
              f"{tokens:>8} {time_s:>7}s {tok_s:>7}")

    done_count = sum(1 for r in results if r.get("done"))
    print(f"\n  {done_count}/{len(results)} runs completed successfully")
    print(f"  Results: {master_path}")
    print(f"{'=' * 90}\n")


def main():
    p = argparse.ArgumentParser(
        description="Run a local model hackathon — multiple models vs multiple challenges",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""\
examples:
  python hackathon.py --config hackathon.json
  python hackathon.py --config hackathon.json --dry-run
  python hackathon.py --models qwen2.5-coder:7b codestral:22b --challenges examples/word-freq.md
  python hackathon.py --config hackathon.json --only-models 7b 14b"""
    )
    p.add_argument("--config", help="Path to hackathon config JSON file")
    p.add_argument("--models", nargs="+", help="Ollama model names (alternative to config)")
    p.add_argument("--challenges", nargs="+", help="Challenge spec paths (alternative to config)")
    p.add_argument("--max-turns", type=int, default=10, help="Default max turns (default: 10)")
    p.add_argument("--runs-dir", help="Output directory for runs (default: ./runs)")
    p.add_argument("--only-models", nargs="+", help="Filter config to only these models (substring match)")
    p.add_argument("--only-challenges", nargs="+", help="Filter config to only these challenges (substring match)")
    p.add_argument("--dry-run", action="store_true", help="Show what would run without running")
    args = p.parse_args()

    # Build config
    if args.config:
        config = load_config(args.config)
    elif args.models and args.challenges:
        config = build_config_from_args(args.models, args.challenges, args.max_turns)
    else:
        p.error("Provide either --config or both --models and --challenges")
        return

    models = config["models"]
    challenges = config["challenges"]

    # Apply filters
    if args.only_models:
        models = [m for m in models
                  if any(f in m["name"] for f in args.only_models)]
    if args.only_challenges:
        challenges = [c for c in challenges
                      if any(f in c["file"] for f in args.only_challenges)]

    runs_dir = Path(args.runs_dir) if args.runs_dir else DEFAULT_RUNS_DIR

    # Show plan
    total = len(models) * len(challenges)
    print(f"\n{'=' * 60}")
    print(f"  LOCAL MODEL HACKATHON")
    print(f"  {len(models)} models x {len(challenges)} challenges = {total} runs")
    print(f"{'=' * 60}")
    for m in models:
        t = f" [{m['type']}]" if "type" in m else ""
        print(f"  {m.get('label', m['name'])}{t}")
    print()
    for c in challenges:
        mt = c.get("max_turns", args.max_turns)
        label = c.get("label", c["file"])
        print(f"  {label} (max {mt} turns)")
    print(f"{'=' * 60}\n")

    if args.dry_run:
        print("Dry run — nothing executed.")
        return

    runs_dir.mkdir(parents=True, exist_ok=True)

    # Run everything
    results = []
    start = time.time()

    for i, model in enumerate(models):
        for j, challenge in enumerate(challenges):
            run_num = i * len(challenges) + j + 1
            ch_label = challenge.get("label", challenge["file"])

            print(f"\n{'#' * 60}")
            print(f"  RUN {run_num}/{total}")
            print(f"  Model:     {model.get('label', model['name'])}")
            print(f"  Challenge: {ch_label}")
            print(f"{'#' * 60}\n")

            challenge_path = Path(challenge["file"])
            if not challenge_path.is_absolute():
                # Resolve relative to the repo root
                challenge_path = Path(__file__).parent / challenge["file"]

            if not challenge_path.exists():
                print(f"  ERROR: challenge file not found: {challenge_path}")
                results.append({
                    "model": model["name"],
                    "model_info": model,
                    "challenge": challenge["file"],
                    "error": f"File not found: {challenge_path}",
                })
                continue

            try:
                mt = challenge.get("max_turns", args.max_turns)
                summary = run_single(model["name"], challenge_path, mt, runs_dir)
                summary["model_info"] = model
                results.append(summary)
            except Exception as e:
                print(f"  ERROR: {e}")
                results.append({
                    "model": model["name"],
                    "model_info": model,
                    "challenge": challenge["file"],
                    "error": str(e),
                })

    # Save master results
    elapsed = round(time.time() - start, 1)
    master = {
        "timestamp": datetime.now().isoformat(),
        "total_runs": total,
        "total_time_s": elapsed,
        "config": config,
        "results": results,
    }

    master_path = runs_dir / f"hackathon_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
    master_path.write_text(json.dumps(master, indent=2))

    print_summary_table(results, elapsed, master_path)


if __name__ == "__main__":
    main()
