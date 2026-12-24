window.renderSlide = function (meta = {}, slide = {}, index = 0, total = 1) {
  const extra = Array.isArray(slide.imageUrls) ? slide.imageUrls : [];
  const urls = [...new Set([slide.imageUrl, ...extra].map(deck.clean).filter(Boolean))];
  deck.setup(meta, { ...slide, mode: slide.mode || "A", imageUrl: urls[0] }, index, total);

  const first = deck.get(".photo");
  const grid = deck.get(".grid");
  grid.replaceChildren(first);
  if (deck.root.classList.contains("mode-a")) {
    for (const url of urls.slice(1, 4)) {
      const cell = document.createElement("div");
      cell.className = "photo";
      cell.style.backgroundImage = `url(${JSON.stringify(url)})`;
      grid.append(cell);
    }
  }

  const kind = deck.clean(slide.slideKind) || (index === 0 ? "cover" : index === total - 1 ? "cta" : "list");
  deck.root.classList.toggle("kind-list", kind === "list");
  const about = deck.clean(slide.about);
  const paragraph = deck.clean(slide.paragraph);
  deck.heading(deck.clean(slide.heading).replace(/\[\s*([^\]]+?)\s*\]/g, "$1"));
  deck.text(".theme", meta.theme);
  deck.text(".note", meta.footer_left === meta.theme ? "" : meta.footer_left);
  deck.text(".about", kind === "list" ? "" : about);
  deck.text(".paragraph", paragraph === about ? "" : paragraph);
  const list = deck.get(".list");
  list.replaceChildren();
  if (kind === "list") {
    for (const line of about.split("\n").map(deck.clean).filter(Boolean).slice(0, 7)) {
      const item = document.createElement("li");
      item.textContent = line;
      list.append(item);
    }
  }
  deck.fit();
};
