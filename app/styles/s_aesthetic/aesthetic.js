window.renderSlide = function (meta = {}, slide = {}, index = 0, total = 1) {
  deck.setup(meta, { mode: "A", ...slide }, index, total);
  deck.text(".heading", slide.heading);
  const seen = new Set([deck.get(".heading").textContent.toLowerCase(), deck.get(".brand").textContent.toLowerCase()]);
  for (const [selector, value] of [[".about", slide.about], [".theme", meta.theme]]) {
    const key = deck.clean(value).toLowerCase();
    deck.text(selector, seen.has(key) ? "" : value);
    seen.add(key);
  }
  deck.fit();
};
