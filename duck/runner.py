"""Run a student's function against a problem's test cases in a separate process.

The code runs inside the student's own Codio box, so the goal here is to keep
an infinite loop or runaway memory use from hanging the web app, not to
sandbox hostile code.
"""
import json
import os
import subprocess
import sys
import tempfile

TIMEOUT_SECONDS = 5

HARNESS = r'''
import json, sys
spec = json.load(open(sys.argv[1]))
results = []
namespace = {}
try:
    exec(compile(spec["code"], "your_code.py", "exec"), namespace)
except Exception as e:
    print(json.dumps({"error": f"{type(e).__name__}: {e}"}))
    sys.exit(0)
fn = namespace.get(spec["function_name"])
if not callable(fn):
    print(json.dumps({"error": f"Could not find a function named {spec['function_name']}()."}))
    sys.exit(0)
for test in spec["tests"]:
    args = json.loads(test["args_json"])
    expected = json.loads(test["expected_json"])
    call = f"{spec['function_name']}({', '.join(repr(a) for a in args)})"
    try:
        actual = fn(*args)
        # Round-trip through JSON so tuples compare equal to lists, etc.
        actual = json.loads(json.dumps(actual))
        passed = actual == expected
        results.append({"call": call, "expected": repr(expected), "actual": repr(actual), "passed": passed})
    except Exception as e:
        results.append({"call": call, "expected": repr(expected), "actual": f"{type(e).__name__}: {e}", "passed": False})
print(json.dumps({"results": results}))
'''


def _limit_resources():
    try:
        import resource

        resource.setrlimit(resource.RLIMIT_CPU, (TIMEOUT_SECONDS, TIMEOUT_SECONDS))
        resource.setrlimit(resource.RLIMIT_AS, (512 * 1024 * 1024, 512 * 1024 * 1024))
    except (ImportError, ValueError, OSError):
        pass


def run_tests(code, function_name, tests):
    """Return {"results": [...], "passed": bool} or {"error": str, "passed": False}."""
    with tempfile.TemporaryDirectory() as tmp:
        spec_path = os.path.join(tmp, "spec.json")
        harness_path = os.path.join(tmp, "harness.py")
        with open(spec_path, "w") as f:
            json.dump({"code": code, "function_name": function_name, "tests": tests}, f)
        with open(harness_path, "w") as f:
            f.write(HARNESS)
        try:
            proc = subprocess.run(
                [sys.executable, "-I", harness_path, spec_path],
                capture_output=True,
                text=True,
                timeout=TIMEOUT_SECONDS,
                cwd=tmp,
                preexec_fn=_limit_resources if os.name == "posix" else None,
            )
        except subprocess.TimeoutExpired:
            return {"error": f"Your code ran longer than {TIMEOUT_SECONDS} seconds. Is there an infinite loop?", "passed": False}

    lines = [line for line in proc.stdout.splitlines() if line.strip()]
    try:
        outcome = json.loads(lines[-1])
    except (IndexError, json.JSONDecodeError):
        message = (proc.stderr or proc.stdout or "Your code crashed.").strip()[-1500:]
        return {"error": message, "passed": False}

    if "error" in outcome:
        return {"error": outcome["error"], "passed": False}
    results = outcome["results"]
    # Anything the student's code printed shows up above the result line.
    output = "\n".join(lines[:-1])[-2000:]
    return {"results": results, "passed": bool(results) and all(r["passed"] for r in results), "output": output}
