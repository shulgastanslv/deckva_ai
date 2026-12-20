window.renderSlide = function (meta = {}, slide = {}, index = 0, total = 1) {
  deck.setup(meta, slide, index, total);
  const list = values => Array.isArray(values) ? values.map(deck.clean).filter(Boolean) : [];
  const chips = list(slide.chips);
  const items = chips.length ? chips : list(slide.questions);
  const number = deck.clean(slide.bigNumber);
  let variant = deck.clean(slide.variant).toLowerCase();
  if (!["blue", "black", "light"].includes(variant)) {
    variant = number || index > 0 ? "light" : "blue";
    if (items.length) variant = "black";
  }
  deck.root.classList.add(`v-${variant}`);
  deck.root.classList.toggle("compact", Boolean(number || items.length));
  deck.text(".category", slide.category || meta.category || meta.theme);
  deck.text(".kicker", number ? "" : slide.kicker);
  deck.text(".big-number", number);
  deck.heading(slide.heading, slide.accentWord);
  deck.text(".about", slide.about);
  deck.text(".pill", slide.pill);
  const container = deck.get(".items");
  container.classList.toggle("chips", Boolean(chips.length));
  container.replaceChildren(...items.map(value => {
    const item = document.createElement("li");
    item.textContent = value;
    return item;
  }));
  deck.fit();
};
