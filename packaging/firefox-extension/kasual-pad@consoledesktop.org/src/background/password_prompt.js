{
  const ASK_ONCE_THE_PAGE_SETTLES_MS = 1000;
  const QUESTION_KEPT_FOR_MS = 30000;
  const submittedAt = new Map();

  const ACCESS_KEYS = {
    remember: () => browser.i18n.getMessage("firefoxRememberPasswordAccessKeys"),
    notNow: () => browser.i18n.getMessage("firefoxNotNowAccessKeys"),
  };

  const isStillToAsk = (tabId) => Date.now() - (submittedAt.get(tabId) ?? -Infinity) < QUESTION_KEPT_FOR_MS;

  const takeTheQuestion = (tabId) => {
    const toAsk = isStillToAsk(tabId);
    submittedAt.delete(tabId);
    return toAsk;
  };

  const askTheTopFrame = (tabId) => {
    if (!isStillToAsk(tabId)) return;
    browser.tabs.sendMessage(tabId, { askAboutThePassword: true }, { frameId: 0 })
      .then((asked) => asked && submittedAt.delete(tabId))
      .catch(() => {});
  };

  const keep = (tabId) => {
    submittedAt.set(tabId, Date.now());
    setTimeout(() => askTheTopFrame(tabId), ASK_ONCE_THE_PAGE_SETTLES_MS);
  };

  browser.tabs.onRemoved.addListener((tabId) => submittedAt.delete(tabId));

  browser.runtime.onMessage.addListener((message, sender) => {
    const tabId = sender.tab?.id;
    if (tabId === undefined) return undefined;
    if (message.passwordSubmitted || message.passwordQuestionLeft) keep(tabId);
    if (message.passwordAnswer) KasualPad.tellTheBridge({ pressAccessKeys: [...ACCESS_KEYS[message.passwordAnswer]()] });
    if (message.anyPasswordQuestion) return Promise.resolve({ askAboutThePassword: takeTheQuestion(tabId) });
    return undefined;
  });
}
