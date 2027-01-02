/** The page that explains each clue type. */

import { element, request, showError } from "./common.js";

/** Describe one clue type, with its example's answer folded away. */
function describe(type) {
  const { example } = type;
  const clue = element("p", `${example.clue} (${example.enumeration})`);
  clue.className = "example";
  return element(
    "section",
    "",
    element("h2", type.name),
    element("p", type.description),
    element("p", type.how_to_spot),
    clue,
    element(
      "details",
      "",
      element("summary", "Show how it works"),
      element("p", "", element("strong", example.answer)),
      element("p", `Definition: “${example.definition}”.`),
      element("p", example.wordplay),
    ),
  );
}

try {
  const types = await request("clue-types");
  document.getElementById("clue-types").append(...types.map(describe));
} catch (error) {
  showError(error.message);
}
