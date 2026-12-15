{
  const SVG = "http://www.w3.org/2000/svg";

  const OUTLINES = {
    back: "M20 12H4M11 5l-7 7 7 7",
    forward: "M4 12h16M13 5l7 7-7 7",
    reload: "M20 4v5h-5M19.4 15a8 8 0 1 1-1-8L20 9",
    home: "M3 11l9-8 9 8M6 9v11h12V9M10 20v-6h4v6",
    clear: "M6 6l12 12M18 6L6 18",
    star: "M12 3l2.8 5.7 6.2.9-4.5 4.4 1.1 6.2-5.6-2.9-5.6 2.9 1.1-6.2L3 9.6l6.2-.9z",
    bookmarks: "M7 3h10v18l-5-4-5 4z",
  };

  const LINE = {
    viewBox: "0 0 24 24",
    fill: "none",
    stroke: "currentColor",
    "stroke-width": "2",
    "stroke-linecap": "round",
    "stroke-linejoin": "round",
  };

  KasualPad.glyph = (name) => {
    const picture = document.createElementNS(SVG, "svg");
    for (const [attribute, value] of Object.entries(LINE)) picture.setAttribute(attribute, value);
    const outline = document.createElementNS(SVG, "path");
    outline.setAttribute("d", OUTLINES[name]);
    picture.append(outline);
    return picture;
  };
}
