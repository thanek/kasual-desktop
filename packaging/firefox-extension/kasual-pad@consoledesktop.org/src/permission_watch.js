if (window.wrappedJSObject) {
  const FIREFOX_ASKS_WITHIN_MS = 600;

  const page = window.wrappedJSObject;
  const pageThen = page.Promise.prototype.then;
  let requests = 0;

  const tell = (message) => browser.runtime.sendMessage(message).catch(() => {});

  const watch = (kinds) => {
    requests += 1;
    const id = requests;
    let settled = false;
    let reported = false;
    setTimeout(() => {
      if (settled) return;
      reported = true;
      tell({ permissionAsked: { id, kinds } });
    }, FIREFOX_ASKS_WITHIN_MS);
    return () => {
      if (settled) return;
      settled = true;
      if (reported) tell({ permissionSettled: id });
    };
  };

  const intercept = (owner, method, call) => {
    if (typeof owner?.[method] !== "function") return;
    const handler = cloneInto({ apply: call }, window, { cloneFunctions: true });
    owner[method] = new page.Proxy(owner[method], handler);
  };

  const inPage = (callback) => exportFunction(callback, window);

  const watchThePromise = (kindsIn) => (native, self, args) => {
    const kinds = kindsIn(args.wrappedJSObject);
    const result = page.Reflect.apply(native, self, args);
    if (kinds.length > 0) {
      const settle = inPage(watch(kinds));
      page.Reflect.apply(pageThen, result, cloneInto([settle, settle], window, { cloneFunctions: true }));
    }
    return result;
  };

  const watchTheCallbacks = (kinds) => (native, self, args) => {
    const [onSuccess, onError, options] = args.wrappedJSObject;
    if (typeof onSuccess !== "function") return page.Reflect.apply(native, self, args);
    const settle = watch(kinds);
    const settlingBefore = (callback) => inPage((value) => {
      settle();
      if (typeof callback === "function") callback(value);
    });
    const passed = new page.Array();
    passed.push(settlingBefore(onSuccess), settlingBefore(onError), options);
    return page.Reflect.apply(native, self, passed);
  };

  const mediaKinds = ([constraints]) => [
    ...(constraints?.video ? ["camera"] : []),
    ...(constraints?.audio ? ["microphone"] : []),
  ];

  intercept(page.Geolocation?.prototype, "getCurrentPosition", watchTheCallbacks(["geolocation"]));
  intercept(page.Geolocation?.prototype, "watchPosition", watchTheCallbacks(["geolocation"]));
  intercept(page.Notification, "requestPermission", watchThePromise(() => ["notifications"]));
  intercept(page.StorageManager?.prototype, "persist", watchThePromise(() => ["persistent-storage"]));
  intercept(page.MediaDevices?.prototype, "getUserMedia", watchThePromise(mediaKinds));
}
