#!/usr/bin/env python3
"""
Compare hackathon results — read run data and build a leaderboard.

Usage:
    python compare.py                          # Latest hackathon results
    python compare.py runs/hackathon_*.json    # Specific results file
    python compare.py --all                    # All individual runs in runs/
    python compare.py --challenge word-freq    # Filter by challenge name
"""

import argparse
import json
import sys
from pathlib import Path

RUNS_DIR = Path.cwd() / "runs"


def load_hackathon(path: Path) -> list[dict]:
    """Load results from a hackathon master JSON file."""
    data = json.loads(path.read_text())
    return data.get("results", [])


def load_all_runs(runs_dir: Path) -> list[dict]:
    """Load all individual summary.json files from a runs directory."""
    results = []
    for f in sorted(runs_dir.glob("*/summary.json")):
        results.append(json.loads(f.read_text()))
    return results


def print_leaderboard(results: list[dict], challenge_filter: str | None = None):
    """Print a ranked leaderboard grouped by challenge."""
    if challenge_filter:
        results = [r for r in results if challenge_filter in r.get("challenge", "")]

    if not results:
        print("No results found.")
        return

    # Group by challenge
    by_challenge: dict[str, list[dict]] = {}
    for r in results:
        ch = r.get("challenge", "unknown")
        by_challenge.setdefault(ch, []).append(r)

    for challenge, runs in sorted(by_challenge.items()):
        # Sort: done first, then fewer turns, then fewer tokens
        runs.sort(key=lambda r: (
            0 if r.get("done") else 1,
            r.get("turns_used", 999),
            r.get("total_tokens", 999999),
        ))

        print(f"\n{'=' * 90}")
        print(f"  CHALLENGE: {challenge}")
        print(f"{'=' * 90}")
        print(f"  {'#':>2}  {'Model':<30} {'Done':>4} {'Turns':>7} "
              f"{'Tokens':>8} {'Time':>8} {'Tok/s':>7}")
        print(f"  {'--':>2}  {'-'*30} {'-'*4} {'-'*7} "
              f"{'-'*8} {'-'*8} {'-'*7}")

        for rank, r in enumerate(runs, 1):
            if "error" in r:
                model = r.get("model_info", {}).get("label", r.get("model", "?"))
                print(f"  {rank:>2}  {model:<30} ERROR: {r['error']}")
                continue

            model = r.get("model_info", {}).get("label", r.get("model", "?"))
            done = "YES" if r.get("done") else "NO"
            turns = f"{r.get('turns_used', 0)}/{r.get('max_turns', 0)}"

            print(f"  {rank:>2}  {model:<30} {done:>4} {turns:>7} "
                  f"{r.get('total_tokens', 0):>8} "
                  f"{r.get('total_time_s', 0):>7}s "
                  f"{r.get('avg_tok_s', 0):>7}")

        done_count = sum(1 for r in runs if r.get("done"))
        print(f"\n  {done_count}/{len(runs)} completed")

    print()


def main():
    p = argparse.ArgumentParser(
        description="Compare hackathon results and show leaderboard",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""\
examples:
  python compare.py
  python compare.py runs/hackathon_20260302_120000.json
  python compare.py --all --challenge todo-api"""
    )
    p.add_argument("file", nargs="?", help="Path to hackathon results JSON file")
    p.add_argument("--all", action="store_true", help="Load all individual run summaries")
    p.add_argument("--challenge", help="Filter by challenge name (substring match)")
    p.add_argument("--runs-dir", help="Runs directory (default: ./runs)")
    args = p.parse_args()

    runs_dir = Path(args.runs_dir) if args.runs_dir else RUNS_DIR

    if args.file:
        results = load_hackathon(Path(args.file))
    elif args.all:
        results = load_all_runs(runs_dir)
    else:
        files = sorted(runs_dir.glob("hackathon_*.json"))
        if not files:
            print("No hackathon results found. Run hackathon.py first.")
            print(f"Looked in: {runs_dir}")
            sys.exit(1)
        print(f"Loading: {files[-1].name}")
        results = load_hackathon(files[-1])

    print_leaderboard(results, args.challenge)


if __name__ == "__main__":
    main()
