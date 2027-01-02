/** Helpers shared by every page. */

/**
 * Create an element. Text is never treated as HTML.
 * @param {string} tag
 * @param {string} [text]
 * @param {...Node} children
 */
export function element(tag, text = "", ...children) {
  const created = document.createElement(tag);
  created.append(text, ...children);
  return created;
}

/** Show a message in the page's error area, or hide it if there is none. */
export function showError(message) {
  const area = document.getElementById("error");
  area.textContent = message;
  area.hidden = !message;
}

/** Turn an error response into one sentence. */
function explain(body) {
  if (typeof body?.detail === "string") return body.detail;
  const first = body?.detail?.[0];
  if (first) return `${first.loc.at(-1)}: ${first.msg}`;
  return "The server could not do that. Please try again.";
}

/**
 * Call the API.
 * @param {string} path
 * @param {string} [method]
 * @param {object} [body]
 */
export async function request(path, method = "GET", body = undefined) {
  let response;
  try {
    response = await fetch(`/api/${path}`, {
      method,
      headers: body ? { "Content-Type": "application/json" } : {},
      body: body && JSON.stringify(body),
    });
  } catch {
    throw new Error("Could not reach the server. Check that it is running.");
  }
  const content = await response.json().catch(() => null);
  if (!response.ok) throw new Error(explain(content));
  return content;
}
