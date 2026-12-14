{
  const toTheTop = ({ keyIntentFromAFrame, cancelFromAFrame }) => ({ keyIntentFromAFrame, cancelFromAFrame });

  browser.runtime.onMessage.addListener((message, sender) => {
    if (sender.tab === undefined) return undefined;
    const fromAFrame = sender.frameId !== 0;
    if (fromAFrame && (message.keyIntentFromAFrame || message.cancelFromAFrame)) {
      browser.tabs.sendMessage(sender.tab.id, toTheTop(message), { frameId: 0 }).catch(() => {});
    } else if (message.keyIntentForAFrame && Number.isInteger(message.frameId)) {
      browser.tabs.sendMessage(sender.tab.id, { keyIntentFromAbove: message.keyIntentForAFrame },
        { frameId: message.frameId }).catch(() => {});
    }
    return undefined;
  });
}
