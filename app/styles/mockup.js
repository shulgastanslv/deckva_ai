const MOCKUP_FILES = {
  phone: "iphone_17_pro__deep_blue_portrait.webp",
  laptop: "macbook_air_13_m5__sky_blue_landscape.webp",
  tablet: "ipad_pro_13_m4__silver_landscape.webp",
  tabletportrait: "ipad_mini__starlight_portrait.webp",
  desktop: "studio_display__silver_landscape.webp",
};

window.renderMockupSlide = function (meta = {}, slide = {}, index = 0, total = 1, fallback = "phone") {
  deck.setup(meta, slide, index, total);
  deck.text(".kicker", slide.tag || meta.theme || meta.category);
  deck.heading(slide.heading);
  deck.text(".about", slide.about);
  const href = String(slide.url || "").trim().replace(/^https?:\/\//i, "").replace(/\/$/, "");
  deck.text(".url", href);
  const requested = String(slide.device || fallback).toLowerCase().replace(/[-_]/g, "");
  const device = MOCKUP_FILES[requested] || MOCKUP_FILES[fallback] || MOCKUP_FILES.phone;
  const frame = deck.get(".frame");
  const screen = deck.get(".screen");
  const image = slide.assetBg || String(slide.mode || "").toUpperCase() === "A" ? String(slide.imageUrl || "") : "";
  if (frame) frame.src = `/mockups/${device}`;
  if (screen) screen.style.backgroundImage = image ? `url(${JSON.stringify(image)})` : "";
  if (frame && screen) {
    const place = () => {
      const box = frame.getBoundingClientRect();
      const host = frame.parentElement.getBoundingClientRect();
      fetch("/mockups/holes.json").then((r) => r.json()).then((holes) => {
        const hole = holes[device];
        if (!hole) return;
        screen.style.left = `${frame.offsetLeft + hole.x * box.width}px`;
        screen.style.top = `${frame.offsetTop + hole.y * box.height}px`;
        screen.style.width = `${hole.width * box.width}px`;
        screen.style.height = `${hole.height * box.height}px`;
      }).catch(() => {});
      void host;
    };
    if (frame.complete) place();
    else frame.onload = place;
  }
  deck.fit();
};
