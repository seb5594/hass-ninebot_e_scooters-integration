// Show active pairing requests in open Home Assistant frontend sessions.
// The source is loaded by add_extra_js_url and needs no dashboard resource.
const NOTICE_PREFIX = "ninebot_e_scooters_pair_";
// Notices come in the language of Home Assistant; only those that ask for
// the power button carry its animation.
const IMAGE_URL = "/api/ninebot_e_scooters/power_button.gif";
// A notice that disappears sooner (a link that dropped before the scooter
// asked for the button) never opens the dialog, so it cannot flash.
const OPEN_DELAY_MS = 1500;
const TEXTS = {
  en: {
    title: "Confirm scooter pairing",
    description: "Press the power button on the scooter once, briefly, now. Keep the scooter switched on.",
    image: "Animation: briefly press the power button",
    close: "Got it",
  },
  de: {
    title: "Scooter-Pairing bestätigen",
    description: "Bitte jetzt einmal kurz die Einschalttaste am Scooter drücken. Lass den Scooter eingeschaltet.",
    image: "Animation: Power-Button kurz drücken",
    close: "Verstanden",
  },
  pt: {
    title: "Confirme o pareamento do patinete",
    description: "Aperte agora o botão liga/desliga do patinete uma vez, rapidamente. Mantenha o patinete ligado.",
    image: "Animação: aperte rapidamente o botão liga/desliga",
    close: "Entendi",
  },
  it: {
    title: "Conferma l'associazione del monopattino",
    description: "Premi ora una volta, brevemente, il pulsante di accensione del monopattino. Lascia il monopattino acceso.",
    image: "Animazione: premi brevemente il pulsante di accensione",
    close: "Ho capito",
  },
};

let subscribedConnection;
let unsubscribe;
let notices = new Map();
let dialog;
let dismissedNotice;
let openTimer;

function texts() {
  const language = document.querySelector("home-assistant")?.hass?.language
    || document.documentElement?.lang || globalThis.navigator?.language || "en";
  return TEXTS[language.split("-")[0].toLowerCase()] || TEXTS.en;
}

function currentPairingNotice() {
  return [...notices.values()].find(({ notification_id: id, message }) =>
    id?.startsWith(NOTICE_PREFIX) && message?.includes(IMAGE_URL)
  );
}

function ensureDialog() {
  if (dialog) return dialog;
  dialog = document.createElement("dialog");
  dialog.setAttribute("aria-labelledby", "ninebot-pairing-title");
  // Explicit positioning keeps the native modal centered despite frontend styles.
  dialog.style.cssText = "position:fixed;inset:0;margin:auto;box-sizing:border-box;width:min(25rem,calc(100vw - 2rem));max-height:calc(100dvh - 2rem);overflow:auto;padding:1.5rem;border:0;border-radius:1rem;box-shadow:0 1rem 3rem #0005;color:var(--primary-text-color,#222);background:var(--card-background-color,#fff);text-align:center";
  const text = texts();
  const title = document.createElement("h2");
  title.id = "ninebot-pairing-title";
  title.textContent = text.title;
  const description = document.createElement("p");
  description.textContent = text.description;
  const animation = document.createElement("img");
  animation.src = IMAGE_URL;
  animation.alt = text.image;
  animation.style.cssText = "display:block;max-height:230px;max-width:100%;margin:1rem auto";
  const close = document.createElement("button");
  close.type = "button";
  close.textContent = text.close;
  close.style.cssText = "padding:.6rem 1rem;border:0;border-radius:.5rem;background:var(--primary-color,#03a9f4);color:white;cursor:pointer";
  close.addEventListener("click", () => dialog.close());
  dialog.addEventListener("close", () => {
    dismissedNotice = currentPairingNotice()?.notification_id;
  });
  dialog.append(title, description, animation, close);
  document.body.append(dialog);
  return dialog;
}

function refreshDialog() {
  const notice = currentPairingNotice();
  if (!notice) {
    dismissedNotice = undefined;
    clearTimeout(openTimer);
    openTimer = undefined;
    if (dialog?.open) dialog.close();
    return;
  }
  if (document.visibilityState === "hidden" || dismissedNotice === notice.notification_id) return;
  if (dialog?.open || openTimer) return;
  openTimer = setTimeout(() => {
    openTimer = undefined;
    const current = currentPairingNotice();
    if (!current || document.visibilityState === "hidden" || dismissedNotice === current.notification_id) return;
    const view = ensureDialog();
    if (!view.open) view.showModal();
  }, OPEN_DELAY_MS);
}

function handleNotificationStream(event) {
  if (event.type === "current") notices = new Map();
  for (const [id, notice] of Object.entries(event.notifications || {})) {
    if (!id.startsWith(NOTICE_PREFIX)) continue;
    if (event.type === "removed") notices.delete(id);
    else notices.set(id, { ...notice, notification_id: id });
  }
  refreshDialog();
}

function findFrontendConnection() {
  return document.querySelector("home-assistant")?.hass?.connection;
}

function subscribeWhenReady() {
  if (!document.body) return;
  const connection = findFrontendConnection();
  if (!connection || connection === subscribedConnection || connection.connected === false) return;
  unsubscribe?.();
  subscribedConnection = connection;
  void connection.subscribeMessage(
    handleNotificationStream,
    { type: "persistent_notification/subscribe" }
  ).then((stop) => {
    if (subscribedConnection === connection) unsubscribe = stop;
    else stop();
  }).catch(() => {
    if (subscribedConnection === connection) subscribedConnection = undefined;
  });
}

document.addEventListener("visibilitychange", refreshDialog);
// Frontend startup and WebSocket reconnect are asynchronous; checking the
// local DOM does not contact the scooter or cause another Bluetooth beep.
setInterval(subscribeWhenReady, 1000);
subscribeWhenReady();
