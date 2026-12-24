window.renderSlide = function (meta = {}, slide = {}, index = 0, total = 1) {
  deck.setup(meta, slide, index, total);
  deck.heading(slide.heading);
  deck.text(".about", slide.about);
  deck.text(".theme", meta.theme);
  const arrow = meta.arrow ?? "→";
  const enabled = meta.showArrow ?? meta.show_arrow ?? true;
  deck.get(".arrow").hidden = !enabled || !arrow || index === total - 1;
  deck.text(".arrow span", arrow === "→" ? "" : arrow);
  deck.fit();
};
