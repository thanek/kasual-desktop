{
  const SECTION_SELECTOR = [
    "h1",
    "h2",
    "h3",
    '[role="heading"]',
    "header",
    "nav",
    "main",
    "aside",
    "footer",
    '[role="banner"]',
    '[role="navigation"]',
    '[role="main"]',
    '[role="complementary"]',
    '[role="contentinfo"]',
    '[role="search"]',
    "section[aria-label]",
    "section[aria-labelledby]",
  ].join(",");

  const SAME_LINE_PX = 8;
  const READING_LINE_RATIO = 0.25;

  const pageTopOf = (element) => element.getBoundingClientRect().top + scrollY;

  const hasArea = (element) => {
    const rect = element.getBoundingClientRect();
    return rect.width > 0 && rect.height > 0;
  };

  const isOnScreen = (element) => {
    const rect = element.getBoundingClientRect();
    return rect.bottom > 0 && rect.top < innerHeight;
  };

  const readingLine = () => scrollY + innerHeight * READING_LINE_RATIO;

  const readingPositionOf = (element) =>
    (element && isOnScreen(element) ? Math.max(pageTopOf(element), readingLine()) : readingLine());

  const sectionStarts = () =>
    Array.from(document.querySelectorAll(SECTION_SELECTOR))
      .filter(hasArea)
      .map(pageTopOf)
      .sort((a, b) => a - b);

  KasualPad.PageSections = Object.freeze({
    READING_LINE_RATIO,

    startNextTo(element, step) {
      const from = readingPositionOf(element);
      const starts = sectionStarts();
      if (step > 0) return starts.find((top) => top > from + SAME_LINE_PX) ?? null;
      const current = starts.findLastIndex((top) => top <= from + SAME_LINE_PX);
      return current > 0 ? starts[current - 1] : null;
    },

    firstOf(candidates, start) {
      return candidates
        .filter((element) => pageTopOf(element) >= start - SAME_LINE_PX)
        .sort((a, b) => pageTopOf(a) - pageTopOf(b) || a.getBoundingClientRect().left - b.getBoundingClientRect().left)
        .at(0) ?? null;
    },

    describeSectionOf(element) {
      const from = readingPositionOf(element);
      const index = sectionStarts().findLastIndex((top) => top <= from + SAME_LINE_PX);
      return index < 0 ? "before the first" : `#${index + 1}`;
    },
  });
}
