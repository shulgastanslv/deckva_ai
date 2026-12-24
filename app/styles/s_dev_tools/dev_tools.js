window.renderSlide = function (meta = {}, slide = {}, index = 0, total = 1) {
  deck.setup(meta, slide, index, total);
  deck.text(".kicker", slide.tag || meta.theme || meta.category);
  deck.heading(slide.heading);
  deck.text(".about", slide.about);
  const href = String(slide.url || "").trim().replace(/^https?:\/\//i, "").replace(/\/$/, "");
  deck.text(".url", href);
  const image = slide.assetBg || String(slide.mode || "").toUpperCase() === "A" ? String(slide.imageUrl || "") : "";
  const logo = deck.get(".logo");
  if (logo) {
    logo.src = image;
    logo.style.display = image ? "" : "none";
  }
  deck.fit();
};
