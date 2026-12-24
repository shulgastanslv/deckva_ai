window.renderSlide = function (meta = {}, slide = {}, index = 0, total = 1) {
  deck.setup(meta, slide, index, total);
  deck.text(".theme", meta.theme || meta.category);
  deck.text(".caption", slide.caption);
  deck.heading(slide.heading, slide.accentWord);
  deck.text(".about", slide.about);
  deck.fit();
};
