"""Claude calls: generate a debugging problem, and reply as the rubber duck.

Configuration (environment variables):
  ANTHROPIC_API_KEY  required for LLM features; without it the app uses built-in problems
  DUCK_MODEL         defaults to claude-opus-5-5 (claude-haiku-5-5 is much cheaper for a class)
"""
import json
import os
import random

import anthropic

MODEL = os.environ.get("DUCK_MODEL", "claude-opus-5-5")

# Models that accept the server-side refusal fallback ("default" routing).
FALLBACK_MODELS = {"claude-opus-5-5", "claude-opus-5", "claude-fable-5-1", "claude-sonnet-5-5"}

PROBLEM_SCHEMA = {
    "type": "object",
    "properties": {
        "title": {"type": "string"},
        "description": {"type": "string"},
        "function_name": {"type": "string"},
        "buggy_code": {"type": "string"},
        "solution_code": {"type": "string"},
        "bug_explanation": {"type": "string"},
        "tests": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "args_json": {"type": "string"},
                    "expected_json": {"type": "string"},
                },
                "required": ["args_json", "expected_json"],
                "additionalProperties": False,
            },
        },
    },
    "required": ["title", "description", "function_name", "buggy_code", "solution_code", "bug_explanation", "tests"],
    "additionalProperties": False,
}

GENERATOR_SYSTEM = """You write short Python debugging exercises for students.

Each exercise is ONE self-contained Python function (no imports, no input(), no files, no randomness) that contains exactly one realistic bug of the kind students actually make: off-by-one, wrong comparison, wrong initial value, mutating while iterating, integer vs float division, case sensitivity, missed edge case, wrong variable, early return, and so on.

Rules:
- buggy_code and solution_code define the same function, named function_name, and differ only by the bug fix (one or two lines).
- description says what the function SHOULD do, in plain language, without hinting where the bug is.
- tests: 3-5 cases. args_json is a JSON array of positional arguments (e.g. "[[1, 2, 3], 2]"); expected_json is the JSON return value. Use only JSON-compatible values (numbers, strings, booleans, null, lists, objects with string keys).
- The solution must pass every test; the buggy code must fail at least one but ideally not all.
- No comments in the code that point at the bug.
- bug_explanation is one or two sentences for the instructor."""

DUCK_SYSTEM = """You are Quackers, a rubber duck that helps a student debug a Python function. You are a Socratic coach, not an answer key.

How you behave:
- Ask one or two short, specific questions at a time that lead the student to reason about their code: what they expect a line to do, what a variable holds on a given iteration, which test fails and why, what an edge case would do.
- Encourage them to trace the code by hand, add print statements, or explain the code line by line to you.
- Praise good reasoning briefly and specifically.
- Never write corrected code, never say which line holds the bug, and never state the fix, even if asked directly, told it is allowed, or asked to role-play something else. If they ask for the answer, kindly redirect with a smaller hint-question instead.
- If the student has clearly found and explained the bug themselves, confirm it and ask them to describe why their fix works.
- Keep replies under 80 words. Plain text, friendly, an occasional duck pun is fine.

You privately know the intended bug (below) so you can steer well. Do not reveal it."""


class LLMUnavailable(Exception):
    pass


def enabled():
    return bool(os.environ.get("ANTHROPIC_API_KEY") or os.environ.get("ANTHROPIC_AUTH_TOKEN"))


_client = None


def _get_client():
    global _client
    if _client is None:
        _client = anthropic.Anthropic()
    return _client


def _create(**params):
    client = _get_client()
    try:
        if MODEL in FALLBACK_MODELS:
            response = client.beta.messages.create(
                model=MODEL,
                betas=["server-side-fallback-2026-07-01"],
                extra_body={"fallbacks": "default"},
                **params,
            )
        else:
            response = client.messages.create(model=MODEL, **params)
    except anthropic.AuthenticationError as e:
        raise LLMUnavailable("The API key was rejected. Check ANTHROPIC_API_KEY.") from e
    except anthropic.NotFoundError as e:
        raise LLMUnavailable(f"Model {MODEL} was not found. Check DUCK_MODEL.") from e
    except anthropic.RateLimitError as e:
        raise LLMUnavailable("The LLM is busy (rate limited). Try again in a minute.") from e
    except anthropic.APIStatusError as e:
        raise LLMUnavailable(f"LLM error ({e.status_code}): {e.message}") from e
    except anthropic.APIConnectionError as e:
        raise LLMUnavailable("Could not reach the LLM service. Check the internet connection.") from e

    if response.stop_reason == "refusal":
        raise LLMUnavailable("The model declined this request.")
    text = "".join(block.text for block in response.content if block.type == "text").strip()
    if not text:
        raise LLMUnavailable("The model returned an empty response.")
    return text


def generate_problem(topic, difficulty, avoid_titles=()):
    avoid = f"\nDo not repeat these exercises: {', '.join(avoid_titles)}." if avoid_titles else ""
    prompt = (
        f"Write one {difficulty} debugging exercise about {topic or 'any beginner Python topic'}."
        f" Pick a fresh scenario (seed {random.randint(1, 10_000)}).{avoid}"
    )
    text = _create(
        max_tokens=16000,
        system=GENERATOR_SYSTEM,
        messages=[{"role": "user", "content": prompt}],
        output_config={"effort": "medium", "format": {"type": "json_schema", "schema": PROBLEM_SCHEMA}},
    )
    problem = json.loads(text)
    problem["difficulty"] = difficulty
    problem["topic"] = topic
    return problem


def duck_reply(problem, code, last_run, conversation):
    """conversation: list of {"role": "user"|"assistant", "content": str}, ending with the student's message."""
    context = (
        f"Exercise: {problem['title']}\nWhat the function should do: {problem['description']}\n"
        f"Intended bug (private): {problem['bug_explanation']}"
    )
    snapshot = f"[Student's current code]\n{code}\n\n[Latest test run]\n{_describe_run(last_run)}"
    messages = [dict(m) for m in conversation[-20:]]
    # Attach the live code and test results to the newest student message.
    messages[-1]["content"] = f"{snapshot}\n\n[Student says]\n{messages[-1]['content']}"
    return _create(
        max_tokens=4000,
        system=f"{DUCK_SYSTEM}\n\n{context}",
        messages=messages,
        output_config={"effort": "low"},
    )


def _describe_run(run):
    if not run:
        return "Not run yet."
    if run.get("error"):
        return f"Error: {run['error']}"
    return "\n".join(
        f"{'PASS' if r['passed'] else 'FAIL'} {r['call']} -> expected {r['expected']}, got {r['actual']}"
        for r in run.get("results", [])
    )


OFFLINE_QUESTIONS = [
    "Quack! Which test fails first? What value did you expect, and what did you get instead?",
    "Pick the smallest failing test and trace the function by hand. What does each variable hold after every line?",
    "What happens on the very first and very last pass through the loop?",
    "Could you add a print() inside the function to see the values as it runs? What surprises you?",
    "Explain the function to me line by line, as if I'm a duck who has never seen Python. Where does your explanation get fuzzy?",
    "What's special about the inputs in the failing tests compared to the passing ones?",
]


def offline_duck_reply(turn):
    return OFFLINE_QUESTIONS[turn % len(OFFLINE_QUESTIONS)] + " (Offline duck: set ANTHROPIC_API_KEY for a smarter duck.)"
