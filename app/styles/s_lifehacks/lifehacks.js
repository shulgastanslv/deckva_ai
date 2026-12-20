window.renderSlide = function (meta = {}, slide = {}, index = 0, total = 1) {
  deck.setup(meta, slide, index, total);
  deck.text(".eyebrow", slide.eyebrow || meta.theme);
  deck.text(".part", slide.part);
  const question = deck.clean(slide.question);
  const raw = deck.clean(slide.heading) || question;
  const accent = raw.match(/\[([^\]]+)\]/);
  const title = raw.replace(/\[([^\]]+)\]/g, "$1");
  deck.heading(title, accent?.[1]);
  deck.text(".question", question.toLowerCase() === title.toLowerCase() ? "" : question);
  deck.text(".about", deck.clean(slide.answer) || slide.about);
  deck.get(".progress").style.setProperty("--progress", `${100 * (index + 1) / total}%`);
  const arrow = meta.arrow ?? "→";
  const enabled = meta.showArrow ?? meta.show_arrow ?? true;
  deck.get(".arrow").hidden = !enabled || !arrow || index === total - 1;
  deck.text(".arrow span", arrow === "→" ? "" : arrow);
  deck.fit();
};
