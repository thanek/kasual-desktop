{
  const LONGER_THAN_FIREFOX_IGNORES_A_NEW_PROMPT_MS = 800;
  const TOP_FRAME = 0;

  const PROMPT_WITH_ITS_OWN_KEYS = {
    geolocation: "Location",
    notifications: "Notifications",
    camera: "Media",
    microphone: "Media",
  };

  const pendingIn = new Map();

  const kindsPendingIn = (tabId) => [...new Set([...(pendingIn.get(tabId)?.values() ?? [])].flat())];

  const tellTheTopFrame = (tabId) => {
    browser.tabs.sendMessage(tabId, { pendingPermissions: kindsPendingIn(tabId) }, { frameId: TOP_FRAME }).catch(() => {});
  };

  KasualPad.permissionAsked = (tabId, request, kinds) => {
    if (!pendingIn.has(tabId)) pendingIn.set(tabId, new Map());
    pendingIn.get(tabId).set(request, kinds);
    tellTheTopFrame(tabId);
  };

  KasualPad.permissionSettled = (tabId, request) => {
    if (pendingIn.get(tabId)?.delete(request)) tellTheTopFrame(tabId);
  };

  const requestsOfFrame = (frameId) => `frame ${frameId} `;

  const forgetTheFrame = ({ tabId, frameId }) => {
    if (frameId === TOP_FRAME) {
      pendingIn.delete(tabId);
      return;
    }
    for (const request of pendingIn.get(tabId)?.keys() ?? []) {
      if (request.startsWith(requestsOfFrame(frameId))) KasualPad.permissionSettled(tabId, request);
    }
  };

  const keyFor = (answer, kind) =>
    browser.i18n.getMessage(`firefox${answer}${PROMPT_WITH_ITS_OWN_KEYS[kind] ?? "Other"}AccessKey`);

  const answerFirefox = (answer, kinds) => {
    const keysOfEveryPrompt = [...new Set(kinds.map((kind) => keyFor(answer, kind)))];
    KasualPad.tellTheBridge({
      pressAccessKeys: kinds.flatMap(() => keysOfEveryPrompt),
      apartMs: LONGER_THAN_FIREFOX_IGNORES_A_NEW_PROMPT_MS,
    });
  };

  browser.webNavigation.onCommitted.addListener(forgetTheFrame);
  browser.tabs.onRemoved.addListener((tabId) => pendingIn.delete(tabId));

  browser.runtime.onMessage.addListener((message, sender) => {
    const tabId = sender.tab?.id;
    if (tabId === undefined) return undefined;
    const { permissionAsked, permissionSettled, permissionsAnswer, anyPendingPermissions } = message;
    const requestNumbered = (id) => requestsOfFrame(sender.frameId) + id;
    if (permissionAsked) KasualPad.permissionAsked(tabId, requestNumbered(permissionAsked.id), permissionAsked.kinds);
    if (permissionSettled) KasualPad.permissionSettled(tabId, requestNumbered(permissionSettled));
    if (permissionsAnswer) {
      pendingIn.delete(tabId);
      answerFirefox(permissionsAnswer.allowed ? "Allow" : "Block", permissionsAnswer.kinds);
    }
    if (anyPendingPermissions) return Promise.resolve({ pendingPermissions: kindsPendingIn(tabId) });
    return undefined;
  });
}
