/** The main page: enter a clue, follow the solve and reveal hints. */

import { element, request, showError } from "./common.js";

const STORED_SESSION = "session";
const find = (id) => document.getElementById(id);

let session = null;
let events = null;
let clock = null;

/** Stop following the current solve. */
function stopFollowing() {
  events?.close();
  clearInterval(clock);
}

/** Show how long the solve has taken, between messages from the server. */
function startClock(elapsed, limit) {
  clearInterval(clock);
  const started = Date.now() - elapsed * 1000;
  const tick = () => {
    const seconds = Math.floor((Date.now() - started) / 1000);
    find("timer").textContent = `${seconds} of up to ${limit} seconds`;
  };
  tick();
  clock = setInterval(tick, 1000);
}

/** Add newly revealed hints, leaving those already shown alone. */
function renderHints(hints) {
  const list = find("hints");
  // A new solve starts again with no hints.
  if (hints.length < list.children.length) list.replaceChildren();
  for (const hint of hints.slice(list.children.length)) {
    const text = element("p", hint.text);
    list.append(element("li", "", element("h3", hint.title), text));
  }
}

/** Show a session exactly as the server describes it. */
function render(view) {
  const isNew = session?.id !== view.id;
  session = view;
  const solving = view.status === "solving";
  if (isNew) {
    find("hints").replaceChildren();
    find("new-letters").value = view.known_letters ?? "";
  }

  find("session").hidden = false;
  find("session-clue").textContent = view.clue;
  const known = view.known_letters ? ` Known: ${view.known_letters}` : "";
  find("session-details").textContent = `${view.model}.${known}`;

  find("solve").disabled = solving;
  find("solving").hidden = !solving;
  if (solving) startClock(view.elapsed, view.time_limit);
  else clearInterval(clock);

  const ready = view.status === "ready";
  const untouched = ready && view.hints.length === 0;
  find("message").textContent = untouched
    ? "Your hints are ready."
    : view.message;
  find("warning").textContent = view.warning ?? "";
  find("warning").hidden = !view.warning;

  renderHints(view.hints);
  const next = find("next-hint");
  next.hidden = !view.next_hint;
  const position = `${view.hints.length + 1} of ${view.total_hints}`;
  next.textContent =
    view.next_hint === "Answer"
      ? "Reveal the answer"
      : `Show hint ${position}: ${view.next_hint}`;
  find("letters-form").hidden = solving;
}

/** Follow a solve until it ends. */
function follow(id) {
  stopFollowing();
  events = new EventSource(`/api/sessions/${id}/events`);
  events.onmessage = (event) => {
    showError("");
    const view = JSON.parse(event.data);
    render(view);
    if (view.status !== "solving") events.close();
  };
  events.onerror = () => {
    const lost = events.readyState === EventSource.CLOSED;
    if (lost) forget();
    showError(
      lost
        ? "This clue is no longer available. Please enter it again."
        : "The connection was lost. Trying to reconnect.",
    );
  };
}

/** Return to having no session. */
function forget() {
  stopFollowing();
  session = null;
  sessionStorage.removeItem(STORED_SESSION);
  find("session").hidden = true;
  find("solve").disabled = false;
}

/** Run an action, showing any problem to the user. */
async function attempt(action) {
  showError("");
  try {
    await action();
  } catch (error) {
    showError(error.message);
  }
}

/** Show a session, and follow it if it is still being solved. */
function open(view) {
  sessionStorage.setItem(STORED_SESSION, view.id);
  render(view);
  if (view.status === "solving") follow(view.id);
}

find("clue-form").addEventListener("submit", (event) => {
  event.preventDefault();
  find("solve").disabled = true;
  attempt(async () => {
    try {
      const view = await request("sessions", "POST", {
        clue: find("clue").value,
        enumeration: find("enumeration").value,
        known_letters: find("letters").value || null,
        model: find("model").value,
        time_limit: Number(find("time-limit").value),
      });
      open(view);
      find("session-clue").focus();
    } catch (error) {
      find("solve").disabled = false;
      throw error;
    }
  });
});

find("cancel").addEventListener("click", () =>
  attempt(async () => {
    const view = await request(`sessions/${session.id}/cancel`, "POST");
    stopFollowing();
    render(view);
    find("session-clue").focus();
  }),
);

find("next-hint").addEventListener("click", () =>
  attempt(async () => {
    const number = session.hints.length + 1;
    const path = `sessions/${session.id}/hints`;
    render(await request(path, "POST", { number }));
    // The button disappears after the last hint, which would lose the focus.
    if (!session.next_hint) find("session-clue").focus();
  }),
);

find("letters-form").addEventListener("submit", (event) => {
  event.preventDefault();
  attempt(async () => {
    const view = await request(
      `sessions/${session.id}/known-letters`,
      "PUT",
      { known_letters: find("new-letters").value || null },
    );
    open(view);
    if (view.status === "solving") find("session-clue").focus();
    else find("message").textContent = "Those letters fit the answer.";
  });
});

/** Fill in the model list and time limit. */
async function loadChoices() {
  const choices = await request("choices");
  find("model").replaceChildren(
    ...choices.models.map(({ id, label }) => {
      const option = element("option", label);
      option.value = id;
      option.selected = id === choices.default_model;
      return option;
    }),
  );
  find("time-limit").value = choices.default_time_limit;
  find("time-limit").max = choices.max_time_limit;
}

/** Return to the clue that was open before the page was reloaded. */
async function restore() {
  const id = sessionStorage.getItem(STORED_SESSION);
  if (!id) return;
  try {
    open(await request(`sessions/${id}`));
  } catch {
    // The server has restarted since, so there is nothing to return to.
    forget();
  }
}

attempt(loadChoices).then(restore);
