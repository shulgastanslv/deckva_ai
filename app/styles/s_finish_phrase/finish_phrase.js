function phrase(value, highlightWord) {
  const heading = deck.text(".heading", value);
  const title = heading.textContent;
  const word = deck.clean(highlightWord).toLowerCase();
  if (!word) return;

  // Select a complete word, not the first matching substring or the ellipsis.
  for (const match of title.matchAll(/[\p{L}\p{M}\p{N}]+(?:[-’'][\p{L}\p{M}\p{N}]+)*/gu)) {
    if (match[0].toLowerCase() !== word) continue;
    const mark = document.createElement("em");
    mark.textContent = match[0];
    heading.replaceChildren(title.slice(0, match.index), mark, title.slice(match.index + match[0].length));
    break;
  }
}

function scatter(slide) {
  const raw = Array.isArray(slide.tags) ? slide.tags : [];
  const tags = [...new Set(raw.map(tag => deck.clean(tag).toLowerCase()).filter(Boolean))];
  const top = deck.get(".top");
  const bottom = deck.get(".bottom");
  top.replaceChildren();
  bottom.replaceChildren();
  // Fill opposite corners first. Both rows stay outside the measured title.
  function place(row, side, value) {
    if (!value) return;
    const hint = document.createElement("span");
    hint.className = side;
    hint.textContent = value;
    row.append(hint);
  }
  place(top, "left", tags[0]);
  place(top, "right", tags[2]);
  place(bottom, "left", tags[3]);
  place(bottom, "right", tags[1]);
  deck.text(".about", tags.length ? "" : slide.about);
}

window.renderSlide = function (meta = {}, slide = {}, index = 0, total = 1) {
  deck.setup(meta, slide, index, total);
  const tag = deck.clean(slide.tag).replace(/^\((.*)\)$/, "$1");
  const topic = deck.clean(slide.topic).replace(/^\((.*)\)$/, "$1");
  deck.text(".tag", tag);
  deck.text(".topic", topic.toLowerCase() === tag.toLowerCase() ? "" : topic);
  phrase(slide.heading, slide.highlightWord || slide.highlight);
  scatter(slide);
  const arrow = meta.arrow ?? "→";
  const enabled = meta.showArrow ?? meta.show_arrow ?? true;
  deck.get(".arrow").hidden = !enabled || !arrow || index === total - 1;
  deck.text(".arrow span", arrow === "→" ? "" : arrow);
  deck.fit();
};
