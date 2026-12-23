window.renderSlide = function (meta = {}, slide = {}, index = 0, total = 1) {
  deck.setup(meta, slide, index, total);
  deck.heading(slide.heading);
  deck.text(".about", slide.about);
  deck.text(".theme", meta.theme);
  deck.fit();
};
