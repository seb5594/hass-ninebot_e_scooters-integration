"use strict";

const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const test = require("node:test");
const vm = require("node:vm");

const BUTTON_REQUEST = '<img src="/api/ninebot_e_scooters/power_button.gif">';

function frontend(language, answers = []) {
  const elements = [];
  const timers = new Map();
  let nextTimer = 1;
  const listeners = {};
  let receive;
  let everySecond;
  const connection = {
    connected: true,
    subscriptions: 0,
    subscribeMessage(callback, request) {
      assert.equal(request.type, "persistent_notification/subscribe");
      connection.subscriptions += 1;
      receive = callback;
      const error = answers.shift();
      return error ? Promise.reject(error) : Promise.resolve(() => {});
    },
  };
  const document = {
    body: { append(element) { elements.push(element); } },
    visibilityState: "visible",
    querySelector() { return { hass: { connection, language } }; },
    addEventListener(type, callback) { listeners[type] = callback; },
    createElement(tag) {
      const events = {};
      return {
        tag, style: {}, open: false, children: [], attributes: {},
        setAttribute(key, value) { this.attributes[key] = value; },
        append(...children) { this.children.push(...children); },
        addEventListener(type, callback) { events[type] = callback; },
        showModal() { this.open = true; },
        close() { this.open = false; events.close?.(); },
        click() { events.click?.(); },
      };
    },
  };
  const filename = path.join(__dirname, "../../../custom_components/ninebot_e_scooters/assets/pairing_dialog.js");
  vm.runInNewContext(fs.readFileSync(filename, "utf8"), {
    document,
    setInterval(callback) { everySecond = callback; return "every second"; },
    clearInterval(id) { if (id === "every second") everySecond = undefined; },
    setTimeout(callback) { timers.set(nextTimer, callback); return nextTimer++; },
    clearTimeout(id) { timers.delete(id); },
  });
  function elapse() {
    for (const [id, callback] of [...timers]) {
      timers.delete(id);
      callback();
    }
  }
  function notify(type, id, message = BUTTON_REQUEST) {
    receive({ type, notifications: { [id]: { notification_id: id, message } } });
    elapse();
  }
  function notifyOnly(type, id, message = BUTTON_REQUEST) {
    receive({ type, notifications: { [id]: { notification_id: id, message } } });
  }
  // Lets the answer to the last request arrive before the next second passes.
  async function seconds(count) {
    for (let second = 0; second < count; second += 1) {
      await new Promise(setImmediate);
      everySecond?.();
    }
    await new Promise(setImmediate);
  }
  return {
    connection, elements, document, notify, notifyOnly, elapse, listeners, seconds,
    isWaiting: () => everySecond !== undefined,
  };
}

test("the page stops looking for the connection once it is subscribed", async () => {
  const view = frontend();
  await view.seconds(3);
  assert.equal(view.connection.subscriptions, 1);
  assert.equal(view.isWaiting(), false);
});

test("a subscription that fails is tried again", async () => {
  const view = frontend("en", [{ code: 3, message: "Connection lost" }]);
  await view.seconds(3);
  assert.equal(view.connection.subscriptions, 2);
  assert.equal(view.isWaiting(), false);
});

test("a Home Assistant without the notification stream is asked only once", async () => {
  const view = frontend("en", [{ code: "unknown_command" }, { code: "unknown_command" }]);
  await view.seconds(3);
  assert.equal(view.connection.subscriptions, 1);
  assert.equal(view.isWaiting(), false);
});

test("nothing is requested while the frontend is offline", async () => {
  const view = frontend("en", [{ code: 3, message: "Connection lost" }]);
  view.connection.connected = false;
  await view.seconds(3);
  assert.equal(view.connection.subscriptions, 1);
  assert.equal(view.isWaiting(), true);
});

test("pairing opens a centered accessible modal and dismisses on completion", () => {
  const view = frontend();
  view.notify("added", "other_integration");
  assert.equal(view.elements.length, 0);
  view.notify("current", "ninebot_e_scooters_pair_entry");
  const dialog = view.elements[0];
  assert.equal(dialog.open, true);
  assert.match(dialog.style.cssText, /position:fixed;inset:0;margin:auto/);
  assert.equal(dialog.attributes["aria-labelledby"], dialog.children[0].id);
  assert.equal(dialog.children[2].src, "/api/ninebot_e_scooters/power_button.gif");
  view.notify("removed", "ninebot_e_scooters_pair_entry");
  assert.equal(dialog.open, false);
});

test("hidden screens wait until visible and acknowledgements suppress repeat prompts", () => {
  const view = frontend();
  const id = "ninebot_e_scooters_pair_entry";
  view.document.visibilityState = "hidden";
  view.notify("added", id);
  assert.equal(view.elements.length, 0);
  view.document.visibilityState = "visible";
  view.listeners.visibilitychange();
  view.elapse();
  const dialog = view.elements[0];
  dialog.children[3].click();
  view.notify("updated", id);
  assert.equal(dialog.open, false);
  view.notify("updated", id, "The scooter did not complete the pairing.");
  view.notify("updated", id, "Aperte o botão de power. " + BUTTON_REQUEST);
  assert.equal(dialog.open, true);
});

test("a notice that disappears at once never opens the dialog", () => {
  const view = frontend();
  const id = "ninebot_e_scooters_pair_flow";
  view.notifyOnly("added", id);
  view.notifyOnly("removed", id);
  view.elapse();
  assert.equal(view.elements.length, 0);
});

for (const [language, title, close] of [
  ["en", "Confirm scooter pairing", "Got it"],
  ["de", "Scooter-Pairing bestätigen", "Verstanden"],
  ["pt-BR", "Confirme o pareamento do patinete", "Entendi"],
  ["it", "Conferma l'associazione del monopattino", "Ho capito"],
  ["fr", "Confirm scooter pairing", "Got it"],
]) {
  test(`the dialog speaks the frontend language: ${language}`, () => {
    const view = frontend(language);
    view.notify("added", "ninebot_e_scooters_pair_entry");
    const dialog = view.elements[0];
    assert.equal(dialog.children[0].textContent, title);
    assert.equal(dialog.children[3].textContent, close);
  });
}
