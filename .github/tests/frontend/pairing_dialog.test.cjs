"use strict";

const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const test = require("node:test");
const vm = require("node:vm");

const BUTTON_REQUEST = '<img src="/api/ninebot_e_scooters/power_button.gif">';

function frontend(language) {
  const elements = [];
  const timers = new Map();
  let nextTimer = 1;
  const listeners = {};
  let receive;
  const connection = {
    connected: true,
    subscribeMessage(callback, request) {
      assert.equal(request.type, "persistent_notification/subscribe");
      receive = callback;
      return Promise.resolve(() => {});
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
    setInterval() {},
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
  return { elements, document, notify, notifyOnly, elapse, listeners };
}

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
