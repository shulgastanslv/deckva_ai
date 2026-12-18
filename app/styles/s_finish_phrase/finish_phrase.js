var FORMATS = {
  pin: [1080, 1350],
  story: [1080, 1920],
  square: [1080, 1080],
  wide: [1920, 1080]
};

function formatId(meta) {
  var canvas = meta && meta.canvas ? meta.canvas : {};
  return String((meta && meta.format) || canvas.format || "pin").toLowerCase();
}

function applyCanvas(meta) {
  var id = formatId(meta);
  var known = Object.prototype.hasOwnProperty.call(FORMATS, id);
  var resolved = known ? id : "pin";
  var size = FORMATS[resolved];
  var root = document.documentElement;
  var w = size[0] + "px";
  var h = size[1] + "px";
  root.style.setProperty("--canvas-w", w);
  root.style.setProperty("--canvas-h", h);
  root.dataset.format = resolved;
  Object.keys(FORMATS).forEach(function (name) {
    root.classList.remove("format-" + name);
  });
  root.classList.add("format-" + resolved);
  root.style.width = w;
  root.style.height = h;
  if (document.body) {
    document.body.style.width = w;
    document.body.style.height = h;
  }
  var slide = document.getElementById("slide") || document.querySelector(".slide");
  if (slide) {
    slide.style.width = w;
    slide.style.height = h;
  }
}

function esc(value) {
  return String(value == null ? "" : value).replace(/[&<>"']/g, function (ch) {
    return ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[ch];
  });
}

function lines(value) {
  return String(value || "").split(/\n+/).map(function (item) { return item.trim(); }).filter(Boolean);
}

function brackets(value) {
  return esc(value || "").replace(/\[([^\]]+)\]/g, "<strong>$1</strong>");
}

function paragraph(value, fallback) {
  var raw = String(value || "").trim();
  return raw || fallback || "";
}

function text(root, selector, value) {
  var scope = root || document;
  var el = scope.querySelector(selector);
  if (el) el.textContent = value == null ? "" : value;
  return el;
}

function modeOf(slide, fallback) {
  var raw = String((slide && slide.mode) || fallback || "A").toUpperCase();
  return raw === "B" ? "B" : "A";
}

function applyMode(root, slide, fallback, extraClass) {
  var mode = modeOf(slide, fallback);
  if (!root) return mode;
  root.className = ("slide mode-" + mode.toLowerCase() + (extraClass ? " " + extraClass : "")).trim();
  return mode;
}

function flag(meta, camel, snake, fallback) {
  if (!meta) return fallback;
  if (camel in meta) return Boolean(meta[camel]);
  if (snake in meta) return Boolean(meta[snake]);
  return fallback;
}

function brandOf(meta, fallback) {
  return String((meta && meta.brand) || fallback || "").trim();
}

function handleOf(meta, fallback) {
  var raw = brandOf(meta, fallback || "@deckva");
  if (!raw) return "";
  return raw.charAt(0) === "@" ? raw : "@" + raw;
}

function counterOf(index, total, meta) {
  if (meta && meta.counter) return String(meta.counter);
  function pad(n) { return String(n).padStart(2, "0"); }
  return pad(index + 1) + " / " + pad(total);
}

function photo(slide, selector, fallbackMode) {
  var el = document.querySelector(selector || ".photo, .image, .bg-photo");
  if (!el) return;
  var mode = modeOf(slide, fallbackMode || "A");
  var url = mode === "A" && slide && slide.imageUrl ? slide.imageUrl : "";
  el.style.backgroundImage = url ? 'url("' + url + '")' : "";
}

function chrome(ctx, options) {
  var opts = options || {};
  var root = ctx.root;
  var meta = ctx.meta || {};
  var showBrand = flag(meta, "showBrand", "show_brand", true);
  var showCounter = flag(meta, "showCounter", "show_counter", true);
  var showArrow = flag(meta, "showArrow", "show_arrow", true);
  if (opts.brand !== false) text(root, ".brand", showBrand ? brandOf(meta) : "");
  if (opts.theme !== false) text(root, ".theme", meta.theme || "");
  if (opts.counter !== false) text(root, ".counter", showCounter ? counterOf(ctx.index, ctx.total, meta) : "");
  if (opts.arrow !== false) text(root, ".arrow", showArrow ? meta.arrow || "\u2192" : "");
}

function slideContext(metaArg, slideArg, indexArg, totalArg) {
  var meta = metaArg || {};
  applyCanvas(meta);
  return {
    root: document.getElementById("slide") || document.querySelector(".slide"),
    meta: meta,
    slide: slideArg || {},
    index: indexArg || 0,
    total: totalArg || 1
  };
}

function lower(value) {
  return String(value ?? "").toLowerCase();
}

const PRESET = [
  { t: 9, l: 8 },
  { t: 16, r: 14 },
  { t: 36, l: 5 },
  { t: 42, r: 5 },
  { t: 56, l: 10 },
  { t: 66, r: 12 },
  { t: 76, l: 5 },
  { t: 86, r: 6 },
];

function buildTitle(heading, highlightWord) {
  const text = lower(heading || "");
  const word = highlightWord ? lower(highlightWord) : "";
  if (!word || !text.includes(word)) {
    document.getElementById("title").textContent = text;
    return;
  }
  const i = text.indexOf(word);
  document.getElementById("title").innerHTML =
    esc(text.slice(0, i)) +
    '<span class="sel-word">' +
    esc(word) +
    '<span class="sel-box"></span><span class="sel-handle tl"></span><span class="sel-handle br"></span></span>' +
    esc(text.slice(i + word.length));
}

function scatterFromSlide(slide) {
  let items = [];
  if (Array.isArray(slide.tags) && slide.tags.length) items = slide.tags;
  else if (slide.about) items = lines(slide.about);
  const layer = document.getElementById("scatter");
  layer.innerHTML = "";
  items.slice(0, 8).forEach((text, i) => {
    const pos = PRESET[i % PRESET.length];
    const el = document.createElement("div");
    el.className = "scatter-phrase";
    if (pos.l != null) el.style.left = pos.l + "%";
    if (pos.r != null) {
      el.style.right = pos.r + "%";
      el.style.left = "auto";
    }
    el.style.top = pos.t + "%";
    el.textContent = lower(text);
    layer.appendChild(el);
  });
}

window.renderSlide = function (metaArg, slideArg, indexArg, totalArg) {
  var ctx = slideContext(metaArg, slideArg, indexArg, totalArg);
  if (!ctx.root) return;
const slide = ctx.slide;
  const meta = ctx.meta;
  applyMode(ctx.root, slide, "A", "preset-v4");
  document.getElementById("brand").textContent = meta.brand || "";
  document.getElementById("arrow").textContent = meta.arrow || "→";
  document.getElementById("ctr").textContent = counterOf(ctx.index, ctx.total, meta);
  const chip = slide.tag || slide.counter || meta.theme || "";
  document.getElementById("chip").textContent = chip
    ? typeof chip === "string" && chip.startsWith("(")
      ? chip
      : "(" + lower(chip) + ")"
    : "";
  const words = (slide.heading || "").trim().split(/\s+/);
  const highlight =
    slide.highlightWord ||
    slide.highlight ||
    words.find((_, i) => i === Math.floor(words.length / 2));
  buildTitle(slide.heading, highlight);
  scatterFromSlide(slide);
  photo(slide, "#photo");
  document.getElementById("topic").textContent = slide.topic ? "(" + lower(slide.topic) + ")" : "";
  document.getElementById("topic").style.display = slide.topic ? "" : "none";
};
