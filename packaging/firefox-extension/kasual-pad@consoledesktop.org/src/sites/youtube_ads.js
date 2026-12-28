{
  const EACH = "[]";
  const EACH_WITH = "[-]";

  const page = window.wrappedJSObject;
  const parse = page.JSON.parse;

  const isAnObject = (value) => value !== null && typeof value === "object";

  const dropElementsWith = (list, name) => {
    for (let index = list.length - 1; index >= 0; index -= 1) {
      if (isAnObject(list[index]) && name in list[index]) list.splice(index, 1);
    }
  };

  const prune = (value, [step, ...further]) => {
    if (!isAnObject(value)) return;
    if (step === EACH) {
      for (let index = 0; index < (value.length ?? 0); index += 1) prune(value[index], further);
    } else if (step === EACH_WITH) dropElementsWith(value, further[0]);
    else if (further.length > 0) prune(value[step], further);
    else delete value[step];
  };

  const leaveOut = (paths) => {
    page.JSON.parse = exportFunction(function (...args) {
      const answer = Reflect.apply(parse, page.JSON, args);
      if (isAnObject(answer)) paths.forEach((path) => prune(answer, path));
      return answer;
    }, page);
  };

  const askForThePaths = async () => {
    const paths = await browser.runtime.sendMessage({ askForTheAdsOfYouTube: true });
    if (Array.isArray(paths)) leaveOut(paths.map((path) => path.split(".")));
  };

  if (!KasualPad.leavesOutTheAds) {
    KasualPad.leavesOutTheAds = true;
    askForThePaths().catch((error) => console.warn(`The ads stay: ${error.message}`));
  }
}
