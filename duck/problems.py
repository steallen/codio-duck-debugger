"""Built-in problems (used when no API key is set or generation fails) and validation."""
import random

from .runner import run_tests

CURATED = [
    {
        "title": "Average of a list",
        "difficulty": "easy",
        "topic": "loops",
        "description": "average(nums) should return the mean of a non-empty list of numbers.",
        "function_name": "average",
        "buggy_code": "def average(nums):\n    total = 0\n    for i in range(1, len(nums)):\n        total += nums[i]\n    return total / len(nums)\n",
        "solution_code": "def average(nums):\n    total = 0\n    for i in range(len(nums)):\n        total += nums[i]\n    return total / len(nums)\n",
        "bug_explanation": "The loop starts at index 1, so the first element is never added (off-by-one).",
        "tests": [
            {"args_json": "[[2, 4, 6]]", "expected_json": "4.0"},
            {"args_json": "[[5]]", "expected_json": "5.0"},
            {"args_json": "[[1, 2, 3, 4]]", "expected_json": "2.5"},
        ],
    },
    {
        "title": "Count vowels",
        "difficulty": "easy",
        "topic": "strings",
        "description": "count_vowels(text) should return how many vowels (a, e, i, o, u, upper or lower case) are in text.",
        "function_name": "count_vowels",
        "buggy_code": "def count_vowels(text):\n    count = 0\n    for ch in text:\n        if ch in \"aeiou\":\n            count += 1\n    return count\n",
        "solution_code": "def count_vowels(text):\n    count = 0\n    for ch in text.lower():\n        if ch in \"aeiou\":\n            count += 1\n    return count\n",
        "bug_explanation": "Upper-case vowels are not counted because the comparison is case-sensitive.",
        "tests": [
            {"args_json": "[\"banana\"]", "expected_json": "3"},
            {"args_json": "[\"APPLE\"]", "expected_json": "2"},
            {"args_json": "[\"Rhythm\"]", "expected_json": "0"},
        ],
    },
    {
        "title": "Largest value",
        "difficulty": "medium",
        "topic": "conditionals",
        "description": "largest(nums) should return the largest number in a non-empty list. Do not use max().",
        "function_name": "largest",
        "buggy_code": "def largest(nums):\n    best = 0\n    for n in nums:\n        if n > best:\n            best = n\n    return best\n",
        "solution_code": "def largest(nums):\n    best = nums[0]\n    for n in nums:\n        if n > best:\n            best = n\n    return best\n",
        "bug_explanation": "best starts at 0, so a list of only negative numbers returns 0.",
        "tests": [
            {"args_json": "[[3, 9, 2]]", "expected_json": "9"},
            {"args_json": "[[-5, -2, -8]]", "expected_json": "-2"},
            {"args_json": "[[7]]", "expected_json": "7"},
        ],
    },
    {
        "title": "Remove duplicates",
        "difficulty": "medium",
        "topic": "lists",
        "description": "unique(items) should return a new list with duplicates removed, keeping the first occurrence order.",
        "function_name": "unique",
        "buggy_code": "def unique(items):\n    result = []\n    for item in items:\n        if item not in items:\n            result.append(item)\n    return result\n",
        "solution_code": "def unique(items):\n    result = []\n    for item in items:\n        if item not in result:\n            result.append(item)\n    return result\n",
        "bug_explanation": "It checks membership in items (always true) instead of in result, so nothing is ever added.",
        "tests": [
            {"args_json": "[[1, 2, 1, 3, 2]]", "expected_json": "[1, 2, 3]"},
            {"args_json": "[[]]", "expected_json": "[]"},
            {"args_json": "[[\"a\", \"a\"]]", "expected_json": "[\"a\"]"},
        ],
    },
    {
        "title": "Word frequency",
        "difficulty": "hard",
        "topic": "dictionaries",
        "description": "word_counts(sentence) should return a dict mapping each lower-cased word (split on spaces) to how many times it appears.",
        "function_name": "word_counts",
        "buggy_code": "def word_counts(sentence):\n    counts = {}\n    for word in sentence.split():\n        word = word.lower()\n        counts[word] = 1\n    return counts\n",
        "solution_code": "def word_counts(sentence):\n    counts = {}\n    for word in sentence.split():\n        word = word.lower()\n        counts[word] = counts.get(word, 0) + 1\n    return counts\n",
        "bug_explanation": "Each word's count is reset to 1 instead of being incremented.",
        "tests": [
            {"args_json": "[\"the cat the hat\"]", "expected_json": "{\"the\": 2, \"cat\": 1, \"hat\": 1}"},
            {"args_json": "[\"Go go GO\"]", "expected_json": "{\"go\": 3}"},
            {"args_json": "[\"\"]", "expected_json": "{}"},
        ],
    },
]


def pick_curated(difficulty=None, exclude_titles=()):
    pool = [p for p in CURATED if p["title"] not in exclude_titles] or CURATED
    matching = [p for p in pool if p["difficulty"] == difficulty] or pool
    return dict(random.choice(matching))


def validate(problem):
    """A usable problem: the solution passes every test and the buggy code fails at least one."""
    tests = problem.get("tests") or []
    if not (2 <= len(tests) <= 8):
        return "needs 2-8 tests"
    solution = run_tests(problem["solution_code"], problem["function_name"], tests)
    if not solution["passed"]:
        return f"reference solution fails: {solution.get('error') or solution.get('results')}"
    buggy = run_tests(problem["buggy_code"], problem["function_name"], tests)
    if buggy["passed"]:
        return "buggy code passes every test"
    return None
