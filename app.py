"""Rubber Duck Debugger: a single-student web app for Codio.

Run with:  python3 app.py   (serves on 0.0.0.0:$PORT, default 3000)
"""
import json
import os
import time
import uuid
from datetime import datetime, timezone

from flask import Flask, jsonify, render_template, request

from duck import llm
from duck.problems import pick_curated, validate
from duck.runner import run_tests

app = Flask(__name__)

PROGRESS_FILE = os.environ.get("PROGRESS_FILE", os.path.join(os.path.dirname(os.path.abspath(__file__)), "progress.json"))
MAX_CODE_CHARS = 10_000
TOPICS = ["loops", "strings", "lists", "conditionals", "dictionaries", "functions and return values", "nested loops"]
DIFFICULTIES = ["easy", "medium", "hard"]

# Problems live in memory (single student, single process). Solutions never leave the server
# until the student asks to reveal them.
PROBLEMS = {}
PUBLIC_FIELDS = ("id", "title", "description", "function_name", "buggy_code", "difficulty", "topic", "source")


def load_progress():
    try:
        with open(PROGRESS_FILE) as f:
            return json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        return {"solved": []}


def save_progress(progress):
    tmp = PROGRESS_FILE + ".tmp"
    with open(tmp, "w") as f:
        json.dump(progress, f, indent=2)
    os.replace(tmp, PROGRESS_FILE)


def public(problem):
    data = {k: problem.get(k) for k in PUBLIC_FIELDS}
    data["tests"] = [{"call": f"{problem['function_name']}{_args_text(t)}", "expected": t["expected_json"]} for t in problem["tests"]]
    return data


def _args_text(test):
    try:
        return "(" + ", ".join(repr(a) for a in json.loads(test["args_json"])) + ")"
    except (json.JSONDecodeError, TypeError):
        return "(...)"


def get_problem():
    problem = PROBLEMS.get((request.get_json(silent=True) or {}).get("problem_id"))
    if problem is None:
        raise LookupError("That problem is no longer loaded (the server may have restarted). Generate a new one.")
    return problem


@app.errorhandler(LookupError)
def missing_problem(e):
    return jsonify({"error": str(e)}), 404


@app.get("/")
def index():
    return render_template("index.html", topics=TOPICS, difficulties=DIFFICULTIES, llm_enabled=llm.enabled(), model=llm.MODEL)


@app.post("/api/problem")
def new_problem():
    body = request.get_json(silent=True) or {}
    topic = body.get("topic") if body.get("topic") in TOPICS else ""
    difficulty = body.get("difficulty") if body.get("difficulty") in DIFFICULTIES else "easy"
    seen = [p["title"] for p in PROBLEMS.values()][-10:]

    problem, notice = None, None
    if llm.enabled():
        for _ in range(2):
            try:
                candidate = llm.generate_problem(topic, difficulty, seen)
            except llm.LLMUnavailable as e:
                notice = f"{e} Using a built-in problem instead."
                break
            except (ValueError, KeyError) as e:
                notice = f"The LLM returned an unusable problem ({e})."
                continue
            problem_issue = validate(candidate)
            if problem_issue is None:
                problem = candidate
                problem["source"] = "generated"
                break
            app.logger.warning("Rejected generated problem: %s", problem_issue)
            notice = "The generated problem didn't check out, so a built-in problem was used."
    if problem is None:
        problem = pick_curated(difficulty, seen)
        problem["source"] = "built-in"

    problem["id"] = uuid.uuid4().hex[:12]
    problem["created"] = time.time()
    PROBLEMS[problem["id"]] = problem
    return jsonify({"problem": public(problem), "notice": notice})


@app.post("/api/run")
def run():
    problem = get_problem()
    code = (request.get_json(silent=True) or {}).get("code", "")[:MAX_CODE_CHARS]
    return jsonify(run_tests(code, problem["function_name"], problem["tests"]))


@app.post("/api/duck")
def duck():
    problem = get_problem()
    body = request.get_json(silent=True) or {}
    conversation = [
        {"role": m["role"], "content": str(m["content"])[:2000]}
        for m in body.get("conversation", [])
        if m.get("role") in ("user", "assistant") and m.get("content")
    ]
    if not conversation or conversation[-1]["role"] != "user":
        return jsonify({"error": "Say something to the duck first."}), 400
    if not llm.enabled():
        return jsonify({"reply": llm.offline_duck_reply(len(conversation) // 2)})
    try:
        reply = llm.duck_reply(problem, body.get("code", "")[:MAX_CODE_CHARS], body.get("last_run"), conversation)
    except llm.LLMUnavailable as e:
        return jsonify({"error": str(e)}), 502
    return jsonify({"reply": reply})


@app.post("/api/reveal")
def reveal():
    problem = get_problem()
    problem["revealed"] = True
    return jsonify({"solution_code": problem["solution_code"], "bug_explanation": problem["bug_explanation"]})


@app.post("/api/submit")
def submit():
    problem = get_problem()
    body = request.get_json(silent=True) or {}
    code = body.get("code", "")[:MAX_CODE_CHARS]
    explanation = body.get("explanation", "").strip()[:2000]
    if len(explanation.split()) < 10:
        return jsonify({"error": "Explain the bug and your fix in at least 10 words."}), 400
    outcome = run_tests(code, problem["function_name"], problem["tests"])
    if not outcome["passed"]:
        return jsonify({"error": "All tests must pass before you submit."}), 400

    progress = load_progress()
    progress["solved"] = [s for s in progress["solved"] if s["problem_id"] != problem["id"]]
    progress["solved"].append({
        "problem_id": problem["id"],
        "title": problem["title"],
        "difficulty": problem["difficulty"],
        "source": problem["source"],
        "function_name": problem["function_name"],
        "description": problem["description"],
        "buggy_code": problem["buggy_code"],
        "tests": problem["tests"],
        "student_code": code,
        "explanation": explanation,
        "revealed_solution": bool(problem.get("revealed")),
        "submitted_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
    })
    save_progress(progress)
    return jsonify({"ok": True, "solved_count": len(progress["solved"])})


@app.get("/api/progress")
def progress():
    solved = load_progress()["solved"]
    return jsonify({"solved": [{k: s[k] for k in ("title", "difficulty", "revealed_solution", "submitted_at")} for s in solved]})


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", "3000")), debug=False)
