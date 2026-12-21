// Shared by styles that use a header, a flexible content slot and a footer.
const deck = (() => {
  const formats = { pin: [1080, 1350], story: [1080, 1920], square: [1080, 1080], wide: [1920, 1080] };
  const root = document.getElementById("slide");
  const get = selector => root.querySelector(selector);
  const clean = value => String(value ?? "").trim();

  function text(selector, value) {
    const el = get(selector);
    if (el) el.textContent = clean(value);
    return el;
  }

  function heading(value, accent) {
    const el = text(".heading", value);
    const title = el.textContent;
    const word = clean(accent);
    if (!word) return;
    const at = title.toLowerCase().indexOf(word.toLowerCase());
    if (at < 0) return;
    const mark = document.createElement("em");
    mark.textContent = title.slice(at, at + word.length);
    el.replaceChildren(title.slice(0, at), mark, title.slice(at + word.length));
  }

  function setup(meta, slide, index, total) {
    const id = clean(meta.format || meta.canvas?.format).toLowerCase();
    const format = Object.hasOwn(formats, id) ? id : "pin";
    const [w, h] = formats[format];
    const html = document.documentElement;
    html.dataset.format = format;
    html.style.setProperty("--canvas-w", `${w}px`);
    html.style.setProperty("--canvas-h", `${h}px`);
    html.lang = meta.language || "ru";
    const palette = meta.palette || {};
    for (const key of ["bg", "text", "secondary", "accent", "surface"]) {
      if (palette[key]) html.style.setProperty(`--${key}`, palette[key]);
    }
    const image = slide.assetBg || clean(slide.mode).toUpperCase() === "A" ? clean(slide.imageUrl) : "";
    root.className = image ? "slide mode-a" : "slide mode-b";
    const photo = get(".photo");
    if (photo) photo.style.backgroundImage = image ? `url(${JSON.stringify(image)})` : "";
    const pad = n => String(n).padStart(2, "0");
    const showBrand = meta.showBrand ?? meta.show_brand ?? true;
    const showCounter = meta.showCounter ?? meta.show_counter ?? true;
    text(".brand", showBrand ? meta.brand : "");
    text(".counter", showCounter ? meta.counter || `${pad(index + 1)} / ${pad(total)}` : "");
  }

  // Fit the actual rendered lines, including Cyrillic and late-loading webfonts.
  function fit() {
    const copy = get(".copy");
    const slot = get(".slot");
    const title = get(".heading");
    copy.style.removeProperty("--scale");
    title.style.removeProperty("font-size");
    title.style.overflowWrap = "normal";
    let size = parseFloat(getComputedStyle(title).fontSize);
    while (title.scrollWidth > title.clientWidth + 1 && size > 56) {
      size = Math.max(56, Math.floor(size * title.clientWidth / title.scrollWidth));
      title.style.fontSize = `${size}px`;
    }
    title.style.removeProperty("overflow-wrap");
    const fits = () => copy.offsetHeight <= slot.clientHeight && copy.scrollWidth <= slot.clientWidth + 1;
    for (let s = 95; s >= 55 && !fits(); s -= 5) {
      copy.style.setProperty("--scale", s / 100);
      title.style.fontSize = `${size * s / 100}px`;
    }
  }

  document.fonts.addEventListener("loadingdone", fit);
  return { root, get, clean, text, heading, setup, fit };
})();
