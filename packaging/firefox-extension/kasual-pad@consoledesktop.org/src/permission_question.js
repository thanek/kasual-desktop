{
  const MESSAGES = {
    geolocation: "permissionGeolocation",
    notifications: "permissionNotifications",
    camera: "permissionCamera",
    microphone: "permissionMicrophone",
    "persistent-storage": "permissionPersistentStorage",
    "local-network": "permissionLocalNetwork",
    "loopback-network": "permissionLoopbackNetwork",
  };

  const REPORTED_AS_GRANTED_EVEN_WHEN_ASKED = ["camera", "microphone"];

  const sameKinds = (some, others) => some.length === others.length && some.every((kind) => others.includes(kind));

  KasualPad.PermissionQuestion = class {
    #dialog;
    #statuses = new Map();
    #pending = [];
    #asked = [];

    constructor(feedback) {
      this.#dialog = new KasualPad.YesNoQuestion(feedback);
      browser.runtime.onMessage.addListener(({ pendingPermissions }) => {
        if (pendingPermissions) this.#follow(pendingPermissions);
      });
      browser.runtime.sendMessage({ anyPendingPermissions: true })
        .then((reply) => reply && this.#follow(reply.pendingPermissions))
        .catch(() => {});
      addEventListener("pagehide", () => this.#dialog.withdraw());
    }

    get dialog() {
      return this.#dialog;
    }

    keepUp({ isCovered }) {
      const kinds = this.#pending.filter((kind) => this.#isUnanswered(kind));
      if (kinds.length === 0) this.#withdraw();
      else if (!isCovered && !(this.#dialog.isOpen && sameKinds(kinds, this.#asked))) this.#ask(kinds);
    }

    #isUnanswered(kind) {
      return REPORTED_AS_GRANTED_EVEN_WHEN_ASKED.includes(kind) || this.#statuses.get(kind)?.state === "prompt";
    }

    async #follow(pending) {
      this.#pending = pending;
      for (const kind of pending) {
        if (!this.#statuses.has(kind)) this.#statuses.set(kind, await navigator.permissions.query({ name: kind }));
      }
    }

    #ask(kinds) {
      this.#asked = kinds;
      this.#dialog.ask({
        question: browser.i18n.getMessage("permissionQuestion", [location.host]),
        details: kinds.map((kind) => browser.i18n.getMessage(MESSAGES[kind])),
        suggested: false,
        onAnswer: (allowed) => {
          this.#pending = [];
          browser.runtime.sendMessage({ permissionsAnswer: { allowed, kinds } }).catch(() => {});
        },
      });
    }

    #withdraw() {
      if (this.#dialog.isOpen) this.#dialog.withdraw();
    }
  };
}
