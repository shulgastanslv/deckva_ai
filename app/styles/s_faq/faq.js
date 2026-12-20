window.renderSlide = function (meta = {}, slide = {}, index = 0, total = 1) {
  editorialPair(meta, slide, index, total, slide.question, deck.clean(slide.answer) || slide.about);
  deck.text(".eyebrow", deck.clean(slide.eyebrow) || meta.theme);
  deck.text(".part", slide.part);
  deck.fit();
};
