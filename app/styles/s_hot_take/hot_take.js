window.renderSlide = function (meta = {}, slide = {}, index = 0, total = 1) {
  editorialPair(meta, slide, index, total, slide.subheading, slide.about);
  deck.text(".tag", deck.clean(slide.tag) || meta.theme);
  deck.fit();
};
