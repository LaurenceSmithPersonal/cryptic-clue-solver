/** The page that lists common short forms and indicators. */

import { element, request, showError } from "./common.js";

const find = (id) => document.getElementById(id);

/** Show the entries that contain the search text. */
function render({ abbreviations, indicators }, search) {
  const wanted = search.trim().toLowerCase();
  const matches = (text) => text.toLowerCase().includes(wanted);

  const rows = Object.entries(abbreviations)
    .filter(([word, short]) => matches(word) || short.some(matches))
    .map(([word, short]) =>
      element("tr", "", element("td", word), element("td", short.join(", "))),
    );
  find("abbreviations").replaceChildren(...rows);

  let found = 0;
  const groups = Object.entries(indicators).flatMap(([type, phrases]) => {
    const shown = matches(type) ? phrases : phrases.filter(matches);
    found += shown.length;
    if (!shown.length) return [];
    const title = type[0].toUpperCase() + type.slice(1);
    return [element("h3", title), element("p", shown.join(", "))];
  });
  find("indicators").replaceChildren(...groups);
  find("count").textContent =
    `Showing ${rows.length} short forms and ${found} indicators.`;
}

try {
  const lists = await request("reference");
  const search = find("search");
  search.addEventListener("input", () => render(lists, search.value));
  render(lists, search.value);
} catch (error) {
  showError(error.message);
}
