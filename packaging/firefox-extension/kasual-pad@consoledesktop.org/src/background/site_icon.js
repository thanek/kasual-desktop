{
  const GIVES_UP_AFTER_MS = 8000;
  const SIZE_OF_A_TOUCH_ICON = 180;
  const SIZE_OF_A_PLAIN_ICON = 32;
  const ICON_LINKS = 'link[rel~="icon" i][href], link[rel~="apple-touch-icon" i][href]';

  const fetchInTime = async (url) => {
    const response = await fetch(url, { signal: AbortSignal.timeout(GIVES_UP_AFTER_MS) });
    if (!response.ok) throw new Error(`${url} answered ${response.status}`);
    return response;
  };

  const isScalable = (link) => link.type === "image/svg+xml" || /\.svg($|\?)/i.test(link.getAttribute("href"));

  const sizeOf = (link) => {
    if (isScalable(link) || link.getAttribute("sizes") === "any") return Infinity;
    const declared = parseInt(link.getAttribute("sizes"), 10);
    return declared || (link.relList.contains("apple-touch-icon") ? SIZE_OF_A_TOUCH_ICON : SIZE_OF_A_PLAIN_ICON);
  };

  const largestFirst = (one, other) => {
    const [size, otherSize] = [sizeOf(one), sizeOf(other)];
    return size === otherSize ? 0 : otherSize - size;
  };

  const iconsDeclaredBy = async (url) => {
    const response = await fetchInTime(url);
    const page = new DOMParser().parseFromString(await response.text(), "text/html");
    return [...page.querySelectorAll(ICON_LINKS)]
      .sort(largestFirst)
      .map((link) => new URL(link.getAttribute("href"), response.url).href);
  };

  const asDataUrl = (blob) => new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.addEventListener("load", () => resolve(reader.result));
    reader.addEventListener("error", () => reject(reader.error));
    reader.readAsDataURL(blob);
  });

  const failUnlessItIsAPicture = async (dataUrl) => {
    const picture = new Image();
    picture.src = dataUrl;
    await picture.decode();
  };

  const pictureAt = async (url) => {
    const dataUrl = await asDataUrl(await (await fetchInTime(url)).blob());
    await failUnlessItIsAPicture(dataUrl);
    return dataUrl;
  };

  KasualPad.findSiteIcon = async (url, iconOfTheTab) => {
    const declared = await iconsDeclaredBy(url).catch(() => []);
    const candidates = [...declared, new URL("/favicon.ico", url).href, iconOfTheTab].filter(Boolean);
    for (const candidate of candidates) {
      const picture = await pictureAt(candidate).catch(() => null);
      if (picture) return picture;
    }
    return null;
  };
}
