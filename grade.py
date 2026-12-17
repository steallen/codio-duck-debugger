"""Codio auto-grader: checks progress.json and re-runs every submitted fix.

Use as a Codio "Advanced Code Test" (Standard Code Test) with the command:
    python3 /home/codio/workspace/grade.py --required 3

Exit code 0 = pass, 1 = fail. A problem counts only if the saved code still passes
its tests, the explanation is at least 10 words, and the solution was not revealed
(use --allow-revealed to count those too).
"""
import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from duck.runner import run_tests  # noqa: E402

DEFAULT_PROGRESS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "progress.json")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--required", type=int, default=3, help="problems the student must solve")
    parser.add_argument("--allow-revealed", action="store_true", help="count problems where the solution was revealed")
    parser.add_argument("--progress", default=os.environ.get("PROGRESS_FILE", DEFAULT_PROGRESS))
    args = parser.parse_args()

    try:
        with open(args.progress) as f:
            solved = json.load(f).get("solved", [])
    except (FileNotFoundError, json.JSONDecodeError):
        print("No submissions found yet. Open the Duck Debugger, fix a problem, and click Submit.")
        return 1

    counted = 0
    for entry in solved:
        title = entry.get("title", "?")
        try:
            outcome = run_tests(entry["student_code"], entry["function_name"], entry["tests"])
        except (KeyError, TypeError):
            print(f"✗ {title}: submission record is incomplete")
            continue
        if not outcome["passed"]:
            print(f"✗ {title}: saved code no longer passes its tests")
        elif len(entry.get("explanation", "").split()) < 10:
            print(f"✗ {title}: explanation is too short")
        elif entry.get("revealed_solution") and not args.allow_revealed:
            print(f"– {title}: solution was revealed, so it doesn't count")
        else:
            counted += 1
            print(f"✓ {title} ({entry.get('difficulty', '?')})")

    print(f"\n{counted} of {args.required} required problems solved.")
    return 0 if counted >= args.required else 1


if __name__ == "__main__":
    sys.exit(main())
