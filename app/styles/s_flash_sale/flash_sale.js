window.renderSlide = function (meta = {}, slide = {}, index = 0, total = 1) {
  deck.setup(meta, { mode: "A", ...slide }, index, total);
  const seen = new Set();
  for (const field of ["heading", "subheading", "about", "tag"]) {
    const value = deck.clean(slide[field]).replace(/\[\s*([^\]]+?)\s*\]/g, "$1");
    const key = value.toLowerCase();
    deck.text(`.${field}`, seen.has(key) ? "" : value);
    seen.add(key);
  }
  const arrow = deck.clean(meta.arrow ?? "→");
  const enabled = meta.showArrow ?? meta.show_arrow ?? true;
  deck.text(".arrow", arrow === "→" ? "" : arrow).hidden = !enabled || !arrow || index >= total - 1;
  deck.fit();
};
