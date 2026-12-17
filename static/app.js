const $ = (id) => document.getElementById(id);
const state = { problem: null, lastRun: null, conversation: [] };

async function api(path, body) {
  const res = await fetch(path, {
    method: body === undefined ? "GET" : "POST",
    headers: { "Content-Type": "application/json" },
    body: body === undefined ? undefined : JSON.stringify(body),
  });
  const data = await res.json().catch(() => ({ error: `Server error (${res.status})` }));
  if (!res.ok) throw new Error(data.error || `Server error (${res.status})`);
  return data;
}

function el(tag, attrs = {}, ...children) {
  const node = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs)) {
    if (k === "class") node.className = v;
    else node.setAttribute(k, v);
  }
  for (const child of children) node.append(child);
  return node;
}

function busy(button, isBusy, label) {
  if (isBusy) {
    button.dataset.label = button.textContent;
    button.textContent = label;
  } else if (button.dataset.label) {
    button.textContent = button.dataset.label;
  }
  button.disabled = isBusy;
}

async function refreshProgress() {
  try {
    const { solved } = await api("/api/progress");
    $("solved-count").textContent = `Solved: ${solved.length}`;
  } catch (_) { /* progress is cosmetic */ }
}

function renderProblem(p) {
  const tests = el("table", { class: "tests" },
    el("tr", {}, el("th", {}, "Call"), el("th", {}, "Should return")));
  for (const t of p.tests) tests.append(el("tr", {}, el("td", {}, el("code", {}, t.call)), el("td", {}, el("code", {}, t.expected))));
  const box = $("problem");
  box.replaceChildren(
    el("h2", {}, p.title, el("span", { class: "badge" }, p.difficulty), el("span", { class: "badge" }, p.source)),
    el("p", {}, p.description),
    el("p", { class: "muted small" }, "The code below has one bug. Edit it, run the tests, and talk it through with the duck."),
    tests,
  );
}

async function newProblem() {
  const button = $("generate");
  busy(button, true, "Generating…");
  $("notice").textContent = "Asking for a fresh buggy function. This can take a few seconds.";
  try {
    const { problem, notice } = await api("/api/problem", { topic: $("topic").value, difficulty: $("difficulty").value });
    state.problem = problem;
    state.lastRun = null;
    state.conversation = [];
    renderProblem(problem);
    $("code").value = problem.buggy_code;
    $("results").replaceChildren();
    $("explanation").value = "";
    $("reveal-box").hidden = true;
    $("editor-card").hidden = false;
    $("submit-card").hidden = false;
    $("chat-input").disabled = false;
    $("chat-send").disabled = false;
    $("chat").replaceChildren();
    addMessage("assistant", "Quack! I'm your rubber duck. Start by telling me what this function is supposed to do, and what it actually does when you run the tests.");
    $("notice").textContent = notice || "";
  } catch (e) {
    $("notice").textContent = e.message;
  } finally {
    busy(button, false);
  }
}

function renderRun(run) {
  const box = $("results");
  if (run.error) {
    box.replaceChildren(el("div", { class: "error" }, run.error));
    return;
  }
  const passed = run.results.filter((r) => r.passed).length;
  const table = el("table", { class: "tests" },
    el("tr", {}, el("th", {}, ""), el("th", {}, "Call"), el("th", {}, "Expected"), el("th", {}, "Got")));
  for (const r of run.results) {
    table.append(el("tr", {},
      el("td", { class: r.passed ? "pass" : "fail" }, r.passed ? "✓" : "✗"),
      el("td", {}, el("code", {}, r.call)),
      el("td", {}, el("code", {}, r.expected)),
      el("td", {}, el("code", {}, r.actual))));
  }
  const summary = el("strong", { class: run.passed ? "pass" : "fail" },
    run.passed ? `All ${passed} tests pass! Now explain your fix below and submit.` : `${passed} of ${run.results.length} tests pass.`);
  box.replaceChildren(summary, table);
  if (run.output) box.append(el("p", { class: "muted small" }, "Printed output:"), el("pre", { class: "output" }, run.output));
}

async function runTests() {
  if (!state.problem) return;
  const button = $("run");
  busy(button, true, "Running…");
  try {
    state.lastRun = await api("/api/run", { problem_id: state.problem.id, code: $("code").value });
    renderRun(state.lastRun);
  } catch (e) {
    renderRun({ error: e.message });
  } finally {
    busy(button, false);
  }
}

function addMessage(role, text, extraClass = "") {
  const node = el("div", { class: `msg ${role} ${extraClass}` }, text);
  $("chat").append(node);
  $("chat").scrollTop = $("chat").scrollHeight;
  return node;
}

async function sendToDuck(event) {
  event.preventDefault();
  const text = $("chat-input").value.trim();
  if (!text || !state.problem) return;
  $("chat-input").value = "";
  addMessage("user", text);
  state.conversation.push({ role: "user", content: text });
  const pending = addMessage("assistant", "The duck is thinking…", "thinking");
  $("chat-send").disabled = true;
  try {
    const { reply } = await api("/api/duck", {
      problem_id: state.problem.id,
      code: $("code").value,
      last_run: state.lastRun,
      conversation: state.conversation,
    });
    pending.remove();
    addMessage("assistant", reply);
    state.conversation.push({ role: "assistant", content: reply });
  } catch (e) {
    pending.remove();
    state.conversation.pop();
    addMessage("assistant", `(${e.message})`, "thinking");
    $("chat-input").value = text;
  } finally {
    $("chat-send").disabled = false;
  }
}

async function submit() {
  const button = $("submit");
  busy(button, true, "Submitting…");
  try {
    const { solved_count } = await api("/api/submit", {
      problem_id: state.problem.id,
      code: $("code").value,
      explanation: $("explanation").value,
    });
    $("solved-count").textContent = `Solved: ${solved_count}`;
    $("notice").textContent = "Submitted! Generate a new problem when you're ready.";
    addMessage("assistant", "Quack-tastic! Fix submitted. Ready for another?");
  } catch (e) {
    $("notice").textContent = e.message;
  } finally {
    busy(button, false);
  }
}

async function reveal() {
  if (!confirm("Reveal the solution? It will be noted on your submission.")) return;
  try {
    const { solution_code, bug_explanation } = await api("/api/reveal", { problem_id: state.problem.id });
    $("reveal-box").replaceChildren(el("p", {}, el("strong", {}, "The bug: "), bug_explanation), el("pre", {}, solution_code));
    $("reveal-box").hidden = false;
  } catch (e) {
    $("notice").textContent = e.message;
  }
}

// Tab inserts four spaces instead of leaving the editor.
$("code").addEventListener("keydown", (e) => {
  if (e.key !== "Tab" || e.shiftKey) return;
  e.preventDefault();
  const t = e.target;
  const start = t.selectionStart;
  t.setRangeText("    ", start, t.selectionEnd, "end");
});
$("chat-input").addEventListener("keydown", (e) => {
  if (e.key === "Enter" && !e.shiftKey) sendToDuck(e);
});

$("generate").addEventListener("click", newProblem);
$("run").addEventListener("click", runTests);
$("reset").addEventListener("click", () => { if (state.problem) $("code").value = state.problem.buggy_code; });
$("chat-form").addEventListener("submit", sendToDuck);
$("submit").addEventListener("click", submit);
$("reveal").addEventListener("click", reveal);
refreshProgress();
