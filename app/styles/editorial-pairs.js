// A headline with an optional second voice (question, exercise, counterpoint or quote).
function editorialPair(meta, slide, index, total, secondLine, body) {
  deck.setup(meta, slide, index, total);
  const raw = deck.clean(slide.heading) || deck.clean(secondLine);
  const title = raw.replace(/\[([^\]]+)\]/g, "$1");
  deck.heading(title, raw.match(/\[([^\]]+)\]/)?.[1]);

  // Ignore differences in quotation marks, spacing and terminal punctuation.
  const key = value => deck.clean(value).toLowerCase()
    .replace(/[«»“”„"‘’]/g, "").replace(/\s+/g, " ").replace(/[.!?…]+$/, "");
  const seen = new Set([key(title)]);
  function unique(value) {
    const id = key(value);
    if (seen.has(id)) return "";
    seen.add(id);
    return deck.clean(value);
  }
  deck.text(".second", unique(secondLine));
  deck.text(".about", unique(body));

  const arrow = deck.clean(meta.arrow ?? "→");
  const visible = (meta.showArrow ?? meta.show_arrow ?? true) && arrow && index < total - 1;
  deck.get(".arrow").hidden = !visible;
  deck.get(".arrow svg").style.display = arrow === "→" ? "" : "none";
  deck.text(".arrow span", visible && arrow !== "→" ? arrow : "");
}
