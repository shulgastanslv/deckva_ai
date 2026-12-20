window.renderSlide = function (meta = {}, slide = {}, index = 0, total = 1) {
  deck.setup(meta, { mode: "A", ...slide }, index, total);
  const raw = deck.clean(slide.heading);
  const marked = raw.match(/\[([^\]]+)\]/);
  if (marked) {
    const accent = document.createElement("em");
    accent.textContent = marked[1].trim();
    const rest = raw.slice(marked.index + marked[0].length).replace(/\[([^\]]+)\]/g, "$1");
    deck.get(".heading").replaceChildren(raw.slice(0, marked.index), accent, rest);
  } else {
    deck.heading(raw, raw.split(/\s+/)[0]);
  }
  const seen = new Set([deck.get(".heading").textContent.toLowerCase(), deck.get(".brand").textContent.toLowerCase()]);
  for (const [selector, value] of [[".about", slide.about], [".theme", meta.theme]]) {
    const key = deck.clean(value).toLowerCase();
    deck.text(selector, seen.has(key) ? "" : value);
    seen.add(key);
  }
  deck.fit();
};
