"use strict";

const $ = (id) => document.getElementById(id);
const names = {
  random: "Random legal move", most: "Most tiles first", largest: "Largest tile first",
  survive: "Next-roll survival", dp_score: "DP · lowest average", dp_shut: "DP · highest shut",
};
const pips = ["⚀", "⚁", "⚂", "⚃", "⚄", "⚅"];
const pct = (value) => (100 * value).toFixed(2) + "%";
const openTiles = [];
let view;
let study;
let chosen = 0;
let history = [];
let rolls = 0;
let busy = false;
let acceptedTarget = $("target").value;

for (let n = 1; n <= 9; n++) {
  const button = document.createElement("button");
  button.type = "button";
  button.textContent = n;
  button.className = "tile";
  button.disabled = true;
  button.addEventListener("click", () => {
    chosen ^= 1 << (n - 1);
    renderSelection();
  });
  $("tiles").append(button);
  openTiles.push(button);
}

function showError(message) {
  $("error").textContent = message;
  $("error").hidden = !message;
}

async function request(command, extra = {}, onSuccess = () => {}) {
  if (busy) return;
  const objective = $("objective").value;
  const target = $("target");
  if (objective === "target" && (!target.value || !target.validity.valid)) {
    target.value = acceptedTarget;
    showError("Enter a whole opponent score from 0 to 45.");
    return;
  }
  showError("");
  busy = true;
  syncControls();
  try {
    const response = await fetch("/api/game", {
      method: "POST",
      headers: {"Content-Type": "application/json"},
      body: JSON.stringify({
        ...view?.state, ...extra, command, objective,
        target: objective === "target" ? Number(target.value) : null,
      }),
    });
    const result = await response.json();
    if (!response.ok) throw new Error(result.error);
    view = result;
    if (objective === "target") acceptedTarget = target.value;
    if (command !== "inspect" || "mask" in extra) chosen = 0;
    onSuccess(result);
  } catch (error) {
    showError(error.message || "Could not reach the local game server.");
  } finally {
    busy = false;
    if (view) render();
    else syncControls();
  }
}

function syncControls() {
  $("roll").disabled = busy || !view || Boolean(view.outcome) || Boolean(view.state.dice.length);
  $("reset").disabled = busy;
  $("example").disabled = busy || !study;
  $("objective").disabled = busy;
  $("target").disabled = busy;
  $("close").disabled = busy || !view?.moves.some((move) => move.action === chosen);
  for (const [index, tile] of openTiles.entries()) {
    tile.disabled = busy || !view?.moves.length || !view.open.includes(index + 1);
  }
  for (const button of $("moves").querySelectorAll("button")) button.disabled = busy;
}

function renderSelection() {
  const selected = [];
  for (const [index, button] of openTiles.entries()) {
    const n = index + 1;
    const isOpen = view.open.includes(n);
    const isSelected = Boolean(chosen & (1 << index));
    button.classList.toggle("closed", !isOpen);
    button.classList.toggle("selected", isSelected);
    button.setAttribute("aria-pressed", String(isSelected));
    button.setAttribute("aria-label", `Tile ${n}, ${isOpen ? "open" : "closed"}`);
    if (isSelected) selected.push(n);
  }
  for (const button of $("moves").querySelectorAll("button")) {
    button.setAttribute("aria-pressed", String(Number(button.dataset.action) === chosen));
  }
  const total = selected.reduce((sum, n) => sum + n, 0);
  $("selection").textContent = view.outcome ? "Start a new game to play again."
    : !view.state.dice.length ? "Roll to see which tiles you can close."
    : !selected.length ? "Pick tiles here or select a legal move in the advisor."
    : `${selected.join(" + ")} = ${total} of ${view.state.dice.reduce((a, b) => a + b, 0)} needed.`;
  syncControls();
}

function renderDice() {
  const {dice} = view.state;
  const faces = dice.length ? dice : Array(view.dice_count).fill(null);
  $("dice").replaceChildren(...faces.map((face) => {
    const die = document.createElement("span");
    die.className = face ? "die" : "die placeholder";
    die.textContent = face ? pips[face - 1] : "–";
    die.setAttribute("aria-label", face ? `Die shows ${face}` : "Unrolled die");
    return die;
  }));
  if (view.outcome) {
    $("turn-title").textContent = view.outcome.shut ? "Box shut!" : "No legal move";
    $("turn-description").textContent = `Final score ${view.outcome.score}.`;
  } else if (dice.length) {
    $("turn-title").textContent = `Roll total ${dice.reduce((a, b) => a + b, 0)}`;
    $("turn-description").textContent = dice.join(" + ") + " · Match the total with open tiles.";
  } else {
    $("turn-title").textContent = "Ready to roll";
    $("turn-description").textContent = view.dice_count === 1
      ? "One die. The open tiles sum to 6 or less." : "Two dice. The open tiles sum to more than 6.";
  }
  $("roll").textContent = view.dice_count === 1 ? "Roll die" : "Roll dice";
}

function renderAdvisor() {
  const kind = $("objective").value;
  $("target-field").hidden = kind !== "target";
  $("metric").textContent = {
    score: "Expected final score if you keep minimizing it after this move.",
    shut: "Chance of finishing at zero if you keep maximizing it after this move.",
    target: "Win equity against that score (win = 1, tie = ½).",
  }[kind];
  const rows = view.moves.map((move) => {
    const button = document.createElement("button");
    button.type = "button";
    button.className = "move" + (move.recommended ? " recommended" : "");
    button.dataset.action = move.action;
    const label = document.createElement("strong");
    label.textContent = move.tiles.join(" + ");
    const tag = document.createElement("small");
    tag.textContent = move.recommended ? "Best for goal" : "";
    const value = document.createElement("span");
    value.className = "move-value";
    value.textContent = kind === "score" ? move.objective_value.toFixed(2) : pct(move.objective_value);
    button.append(label, tag, value);
    button.addEventListener("click", () => {
      chosen = move.action;
      renderSelection();
    });
    return button;
  });
  if (!rows.length) {
    const empty = document.createElement("p");
    empty.className = "move-empty";
    empty.textContent = view.outcome ? "This round is over." : "Roll to see legal combinations and their values.";
    rows.push(empty);
  }
  $("moves").replaceChildren(...rows);
  $("moves").scrollTop = 0;
}

function render() {
  $("remaining").textContent = view.remaining;
  $("turn-count").textContent = rolls + (rolls === 1 ? " roll" : " rolls");
  $("log").replaceChildren(...history.map((message) => {
    const item = document.createElement("li");
    item.textContent = message;
    return item;
  }));
  renderDice();
  renderAdvisor();
  renderSelection();
}

$("roll").addEventListener("click", () => request("roll", {}, (result) => {
  rolls++;
  history.push(`Rolled ${result.state.dice.join(" + ")}${result.outcome ? " · No legal move" : ""}`);
}));
$("close").addEventListener("click", () => {
  const move = view.moves.find((entry) => entry.action === chosen);
  if (move) request("close", {action: chosen}, () => history.push(`Closed ${move.tiles.join(" + ")}`));
});
$("reset").addEventListener("click", () => request("new", {}, () => {
  history = [];
  rolls = 0;
}));
$("example").addEventListener("click", () => {
  if (!study) return;
  $("objective").value = "score";
  const {example} = study;
  request("inspect", {mask: example.mask, dice: example.dice}, () => {
    history = example.path.map((step) => `Demo · Rolled ${step.dice.join(" + ")} and closed ${step.close.join(" + ")}`);
    history.push(`Demo · Rolled ${example.dice.join(" + ")}`);
    rolls = example.path.length + 1;
  });
});
$("objective").addEventListener("change", () => {
  $("target-field").hidden = $("objective").value !== "target";
  request(view ? "inspect" : "new");
});
$("target").addEventListener("change", () => request(view ? "inspect" : "new"));
function renderStudy(report) {
  $("study-meta").textContent = `${report.trials.toLocaleString()} simulated rounds per policy · seed ${report.seed}`;
  for (const [name, result] of Object.entries(report.policies)) {
    const row = $("results").insertRow();
    if (name.startsWith("dp_")) row.className = "best-row";
    const values = [
      names[name], result.exact.mean.toFixed(2), pct(result.exact.shut),
      result.simulated.mean.toFixed(2), pct(result.simulated.shut),
    ];
    for (const value of values) row.insertCell().textContent = value;
  }
  const bands = [[0, 0], [1, 10], [11, 20], [21, 30], [31, 45]];
  const masses = bands.map(([lo, hi]) => ["random", "dp_score"].map((policy) =>
    report.policies[policy].exact.distribution.slice(lo, hi + 1).reduce((a, b) => a + b, 0)
  ));
  const max = Math.max(...masses.flat());
  for (const [index, [lo, hi]] of bands.entries()) {
    const row = document.createElement("div");
    row.className = "chart-row";
    const label = document.createElement("span");
    label.textContent = lo === hi ? lo : `${lo}–${hi}`;
    const bars = document.createElement("div");
    bars.className = "bar-group";
    for (const [series, mass] of masses[index].entries()) {
      const bar = document.createElement("div");
      bar.className = "bar";
      bar.style.width = `${100 * mass / max}%`;
      bar.title = `${series ? names.dp_score : names.random}: ${pct(mass)}`;
      bar.setAttribute("aria-label", bar.title);
      bar.setAttribute("role", "img");
      bars.append(bar);
    }
    row.append(label, bars);
    $("chart").append(row);
  }
  const {paired_gain: gain, independent_duel: duel} = report.policies.dp_score;
  $("study-note").textContent = `Compared with random on matched dice, score DP lowered the average by ${gain.mean.toFixed(2)} points (95% CI ${gain.ci95.map((x) => x.toFixed(2)).join("–")}). With independent dice it won ${pct(duel.wins / report.trials)} of comparisons and tied ${pct(duel.ties / report.trials)}.`;
}

Promise.all([
  request("new"),
  fetch("/results.json").then((response) => {
    if (!response.ok) throw new Error("The experiment results could not be loaded.");
    return response.json();
  }).then((report) => {
    study = report;
    renderStudy(report);
    syncControls();
  }),
]).catch((error) => showError(error.message));
