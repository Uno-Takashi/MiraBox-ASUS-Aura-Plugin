// Property inspector for the ASUS Aura Plugin (unofficial).
// Binds every <select> or <input> with data-setting="name" data-default="value" to the action's settings: a change is
// saved at once (setSettings, the whole settings object), and the plugin redraws the key or knob.
// The "target" select is filled from the plugin:
//   sendToPlugin {"request": "listDevices"} -> the devices listed so far (nothing is asked of the Aura SDK)
//   sendToPlugin {"request": "findDevices"} -> list them now: this takes control of the lighting from Armoury Crate
//   (the SDK lists devices only to the program in control), so it is sent only when the user presses the button.
// Both answer sendToPropertyInspector {"devices": [{"id", "name", "label"}], "listed", "available", "reason", "error"}.
"use strict";

let socket = null;
let piUUID = null;
let actionUUID = null;
let settings = {};
let answer = null; // the plugin's last answer, null until it came

function option(select, value, text) {
  const o = document.createElement("option");
  o.value = value;
  o.textContent = text;
  select.appendChild(o);
}

function fillTargets() {
  const select = document.querySelector("select[data-setting='target']");
  if (!select) return;
  const saved = settings.target || "";
  const devices = (answer && answer.devices) || [];
  select.textContent = "";
  option(select, "", "All Aura devices");
  devices.forEach((d) => option(select, d.id, `${d.label}: ${d.name}`));
  if (saved && !devices.some((d) => d.id === saved)) {
    option(select, saved, answer && answer.listed ? "Saved device (not found)" : "Saved device");
  }
}

function status() {
  const el = document.getElementById("status");
  if (!el) return;
  if (!answer) {
    el.textContent = "";
  } else if (!answer.available) {
    el.textContent = answer.reason || "The Aura SDK is not available.";
  } else if (answer.error) {
    el.textContent = answer.error;
  } else if (!answer.listed) {
    el.textContent = "Devices are listed after the first press or turn, or with the button (it takes control of the lighting from Armoury Crate).";
  } else {
    el.textContent = "";
  }
}

function fill() {
  fillTargets();
  document.querySelectorAll("[data-setting]").forEach((el) => {
    if (el === document.activeElement && el.tagName === "INPUT") return; // do not overwrite what is being typed
    const value = settings[el.dataset.setting];
    el.value = value === undefined || value === "" ? el.dataset.default : value;
  });
  status();
}

function send(message) {
  if (socket && socket.readyState === WebSocket.OPEN) socket.send(JSON.stringify(message));
}

function save(el) {
  settings[el.dataset.setting] = el.value;
  send({ event: "setSettings", context: piUUID, payload: settings });
}

function request(name) {
  send({ event: "sendToPlugin", action: actionUUID, context: piUUID, payload: { request: name } });
}

// Stream Dock calls this when the property inspector opens.
// eslint-disable-next-line no-unused-vars
function connectElgatoStreamDeckSocket(port, uuid, registerEvent, appInfo, actionInfo) {
  piUUID = uuid;
  try {
    const info = JSON.parse(actionInfo);
    actionUUID = info.action;
    settings = info.payload.settings || {};
  } catch (e) {
    settings = {};
  }
  fill();
  socket = new WebSocket("ws://127.0.0.1:" + port);
  socket.onopen = () => {
    send({ event: registerEvent, uuid: uuid });
    send({ event: "getSettings", context: uuid });
    request("listDevices");
  };
  socket.onmessage = (message) => {
    const data = JSON.parse(message.data);
    const payload = data.payload || {};
    if (data.event === "didReceiveSettings") {
      settings = payload.settings || {};
      fill();
    } else if (data.event === "sendToPropertyInspector" && Array.isArray(payload.devices)) {
      answer = payload;
      fill();
    }
  };
}

document.addEventListener("change", (event) => {
  if (event.target.dataset && event.target.dataset.setting) save(event.target);
});

document.addEventListener("click", (event) => {
  if (event.target.id === "find") request("findDevices");
});
