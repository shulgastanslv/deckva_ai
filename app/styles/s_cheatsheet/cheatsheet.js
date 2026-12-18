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

const BURST_SVG = `
      <svg viewBox="0 0 100 100" xmlns="http://www.w3.org/2000/svg">
        <g fill="currentColor">
          <rect x="46" y="0" width="8" height="40"/>
          <rect x="46" y="60" width="8" height="40"/>
          <rect x="0" y="46" width="40" height="8"/>
          <rect x="60" y="46" width="40" height="8"/>
          <rect x="14" y="14" width="8" height="38" transform="rotate(-45 18 18)"/>
          <rect x="78" y="14" width="8" height="38" transform="rotate(45 82 18)"/>
          <rect x="14" y="48" width="8" height="38" transform="rotate(45 18 82)"/>
          <rect x="78" y="48" width="8" height="38" transform="rotate(-45 82 82)"/>
        </g>
      </svg>`;

    function accentHeading(heading, accentWord) {
      if (!heading) return '';
      if (!accentWord) return esc(heading);
      const re = new RegExp(`(${accentWord.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')})`, 'gi');
      return esc(heading).replace(re, '<span class="accent">$1</span>');
    }

    function renderVariant(variant, slide, meta) {
      const v = (variant || 'black').toLowerCase();
      const body = document.getElementById('body');
      const heading = accentHeading(slide.heading || '', slide.accentWord || '');
      const about = esc(slide.about || '');

      if (v === 'blue') {
        // обложка или решение
        if (slide.bigNumber || slide.mockup) {
          body.innerHTML = `
            <div class="mockup-wrap">
              <div class="mock-card c1"><div class="mock-donut"></div></div>
              <div class="mock-card c2">
                <div style="font:700 22px Inter;color:#111">ANALYTICS</div>
                <div class="mock-bars"><span></span><span></span><span></span><span></span></div>
              </div>
              <div class="mock-card c3">
                <div class="heading">${heading}</div>
                <div class="about">${about}</div>
              </div>
            </div>
          `;
          body.className = 'body solution';
          return;
        }

        body.className = 'body cover-blue';
        body.innerHTML = `
          <div class="burst tr" style="color:#3E66FF">${BURST_SVG}</div>
          <div class="burst bl" style="color:#3E66FF">${BURST_SVG}</div>
          <div class="heading">${heading}</div>
          <div class="kicker">${esc(slide.kicker || '')}</div>
          <div class="sub">${about}</div>
        `;
        return;
      }

      if (v === 'light') {
        if (slide.bigNumber) {
          body.className = 'body stat';
          body.innerHTML = `
            <div class="big-wrap">
              <div class="big-circle"></div>
              <div class="big-number">${esc(slide.bigNumber)}</div>
            </div>
            <div class="heading">${heading}</div>
            <div class="about">${about}</div>
          `;
          return;
        }

        // финал CTA
        body.className = 'body final';
        body.innerHTML = `
          <div class="burst tr" style="color:#0B0B0C">${BURST_SVG}</div>
          <div class="burst bl" style="color:#0B0B0C">${BURST_SVG}</div>
          <div class="heading">${heading}</div>
          <div class="about">${about}</div>
        `;
        return;
      }

      // black: чеклист или чипсы
      if (slide.chips && slide.chips.length) {
        body.className = 'body checklist';
        body.innerHTML = `
          <div class="heading">${heading}</div>
          <div class="about">${about}</div>
          <div class="chips-grid">
            ${slide.chips.map(c => `<div class="chip">${esc(c)}</div>`).join('')}
          </div>
        `;
        return;
      }

      body.className = 'body checklist';
      const questions = slide.questions || slide.chips || [];
      body.innerHTML = `
        <div class="burst tr" style="color:#1A1A1C">${BURST_SVG}</div>
        <div class="heading">${heading}</div>
        <div class="about">${about}</div>
        <div class="pills-stack">
          ${questions.map(q => `<div class="pill-q">${esc(q)}</div>`).join('')}
        </div>
      `;
    }

window.renderSlide = function (metaArg, slideArg, indexArg, totalArg) {
  var ctx = slideContext(metaArg, slideArg, indexArg, totalArg);
  if (!ctx.root) return;
const variant = ctx.slide.variant || (
        ctx.index === 0 ? 'blue' :
        ctx.index === ctx.total - 1 ? 'light' :
        (ctx.index % 3 === 1 ? 'light' : 'black')
      );

      ctx.root.className = 'slide v-' + variant;
      text(ctx.root, '.top-row .brand', ctx.meta.brand || 'growlab');
      text(ctx.root, '.top-row .category', ctx.slide.category || ctx.meta.category || 'business');
      text(ctx.root, '#counter', (ctx.index + 1) + '/' + ctx.total);
      text(
        ctx.root,
        '#pill-text',
        ctx.slide.pill || (ctx.index === ctx.total - 1 ? 'НАПИСАТИ В DIRECT' : 'ПРОЧИТАТЬ')
      );
      renderVariant(variant, ctx.slide, ctx.meta);
};
