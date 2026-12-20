window.renderSlide = function (meta = {}, slide = {}, index = 0, total = 1) {
  deck.setup(meta, slide, index, total);
  deck.text(".theme", meta.theme);
  deck.heading(slide.heading);
  deck.get(".progress").style.setProperty("--progress", `${100 * (index + 1) / total}%`);

  const list = deck.get(".features");
  const template = document.getElementById("feature");
  const features = Array.isArray(slide.features) ? slide.features : [];
  list.replaceChildren();
  for (const feature of features.slice(0, 3)) {
    const title = deck.clean(feature?.title);
    const about = deck.clean(feature?.about);
    if (!title && !about) continue;
    const item = template.content.firstElementChild.cloneNode(true);
    if (typeof feature.unlocked === "boolean") item.dataset.unlocked = feature.unlocked;
    item.querySelector("h2").textContent = title;
    item.querySelector("p").textContent = about === title ? "" : about;
    list.append(item);
  }
  deck.text(".about", list.childElementCount ? "" : slide.about);
  deck.fit();
};
