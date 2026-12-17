# Rubber Duck Debugger (single-player, Codio edition)

A small web app for one student at a time. Claude writes a short Python
function with one realistic bug. The student:

1. reads what the function should do and the test cases,
2. edits the code and clicks **Run tests**,
3. talks it through with the duck (it asks Socratic questions and won't give the fix),
4. once every test passes, writes a short explanation and clicks **Submit**.

Submissions go to `progress.json`, and `grade.py` re-checks them for Codio auto-grading.

Generated problems are checked before a student sees them: the reference solution
must pass every test and the buggy version must fail at least one. If generation
fails, or no API key is set, the app uses a built-in set of problems and a
"canned" duck, so it still works offline.

## Files

| File | Purpose |
| --- | --- |
| `app.py` | Flask web server (port 3000) |
| `duck/llm.py` | Claude prompts: problem generator and duck |
| `duck/runner.py` | Runs student code against tests in a subprocess (5 s timeout) |
| `duck/problems.py` | Built-in problems + validation |
| `grade.py` | Codio auto-grader |
| `.codio` | Codio Run menu and Preview button |
| `setup.sh`, `run.sh` | Install packages / start the app |

## Set it up in Codio (instructor)

1. **Create a project.** In Codio, create a new project using a Python stack
   (Ubuntu 22.04 or later with Python 3.8+). Upload this folder's contents to
   the project root (`/home/codio/workspace`), or `git clone` them there.
2. **Add the API key.** Copy `.env.example` to `.env` and set `ANTHROPIC_API_KEY`.
   To keep costs low for a whole class, also set `DUCK_MODEL=claude-haiku-5-5`.
   The default is `claude-opus-5-5`.
3. **Install and run.** From Codio's **Run** menu choose **Install**, then
   **Start Duck Debugger**. Open it from the **Preview** menu (**Duck Debugger**).
   If the Preview link doesn't open, use the box's port-3000 URL
   (`https://<box-name>-3000.codio.io`).
4. **Write the assignment page.** Add a Guide page, for example:
   > Click **Run → Start Duck Debugger**, then **Preview → Duck Debugger**.
   > Solve at least 3 problems (at least one medium). For each one, talk to the
   > duck before you change any code, then explain the bug in your own words.
   > Revealing the solution means that problem won't count.
5. **Add auto-grading.** Add an *Advanced Code Test* (Standard Code Test) with:
   ```bash
   python3 /home/codio/workspace/grade.py --required 3
   ```
   It passes when at least 3 submissions still pass their tests, have a
   10+ word explanation, and didn't use **Reveal solution**. Add `--allow-revealed`
   to count those too.
6. **Publish** the project as an assignment in your course.

### Things to know

- **The API key is visible to students.** Anything in a student's Codio box,
  including `.env`, can be read by that student. Use a dedicated key in its own
  Anthropic Console workspace with a monthly spend limit, and rotate it after the term.
  If your school runs an API proxy, point `ANTHROPIC_BASE_URL` at it instead.
- **Cost.** Each new problem is one generation request, and each duck reply is one
  small request. With `claude-haiku-5-5` a whole assignment costs a tiny fraction of
  what it costs on Opus. Check your Console usage after a pilot run.
- **`progress.json` is not tamper-proof.** The grader re-runs every saved fix
  against its tests, but a determined student could edit the file by hand.
  Read the explanations, or spot-check them, if this is high-stakes.
- **Student code runs in the student's own box**, in a separate process with
  a 5-second time limit, so an infinite loop won't freeze the app.
- Problems live in memory: restarting the app clears the current problem,
  but submitted work stays in `progress.json`.

## Run it locally

```bash
python3 -m pip install -r requirements.txt
ANTHROPIC_API_KEY=sk-ant-... python3 app.py
```

Then open <http://localhost:3000>.
