"""krakow-ebok: Kraków household portals -> MQTT (Home Assistant discovery).

- e-BOK Wodociągi Miasta Krakowa: water invoices, amount to pay, due dates.
- Krakowski Portal Podatnika: local taxes / fees to pay, due dates, e-payment history.

Each portal is optional (empty login = off). One login attempt per read; after a refused login or a
CAPTCHA the portal is paused (no automatic retries) until the Refresh button or an add-on restart,
so a wrong password never locks the account. Passwords are never logged; bank account numbers are masked.
"""
import json
import logging
import os
import signal
import threading
import time

import paho.mqtt.client as mqtt

from podatki import Podatki
from wodociagi import Wodociagi

OPTIONS = os.environ.get("OPTIONS_FILE", "/data/options.json")
DEFAULTS = {
    "wodociagi_login": "", "wodociagi_password": "", "wodociagi_interval_h": 12,
    "podatki_login": "", "podatki_password": "", "podatki_interval_h": 168,
    "base_topic": "krakow_ebok", "log_level": "info",
}
log = logging.getLogger("krakow-ebok")

# key, name, unit, device_class, icon
PORTALS = {
    "wodociagi": {
        "device": "Wodociągi Kraków e-BOK", "manufacturer": "Wodociągi Miasta Krakowa",
        "url": "https://ebok.wodociagi.krakow.pl",
        "sensors": [
            ("to_pay", "To pay", "PLN", "monetary", "mdi:water-alert"),
            ("next_due", "Next due date", None, None, "mdi:calendar-alert"),
            ("last_amount", "Last invoice amount", "PLN", "monetary", "mdi:file-document"),
            ("last_issued", "Last invoice issued", None, None, "mdi:calendar"),
            ("last_due", "Last invoice due", None, None, "mdi:calendar-clock"),
            ("last_number", "Last invoice number", None, None, "mdi:pound"),
            ("status", "Status", None, None, "mdi:water-check"),
        ],
    },
    "podatki": {
        "device": "Krakowski Portal Podatnika", "manufacturer": "Urząd Miasta Krakowa",
        "url": "https://kpp.um.krakow.pl",
        "sensors": [
            ("to_pay", "To pay", "PLN", "monetary", "mdi:bank"),
            ("next_due", "Next due date", None, None, "mdi:calendar-alert"),
            ("last_payment", "Last payment", None, None, "mdi:calendar-check"),
            ("paid_this_year", "Paid this year", "PLN", "monetary", "mdi:cash-check"),
            ("portal_updated", "Portal data as of", None, None, "mdi:update"),
            ("status", "Status", None, None, "mdi:bank-check"),
        ],
    },
}


def load_options():
    o = dict(DEFAULTS)
    try:
        with open(OPTIONS, encoding="utf-8") as f:
            o.update({k: v for k, v in json.load(f).items() if v is not None})
    except FileNotFoundError:
        pass
    return o


class App:
    def __init__(self, o):
        self.o = o
        self.base = o["base_topic"].strip("/")
        self.enabled = {p: bool(o[p + "_login"] and o[p + "_password"]) for p in PORTALS}
        self.paused = {p: False for p in PORTALS}
        self.next = {p: 0.0 for p in PORTALS}
        self.todo = set()
        self.wake = threading.Event()
        self.stop = False
        cid = "krakow-ebok-%d" % os.getpid()
        try:
            self.c = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id=cid)
        except AttributeError:  # paho-mqtt < 2
            self.c = mqtt.Client(client_id=cid)
        if os.environ.get("MQTT_USER"):
            self.c.username_pw_set(os.environ["MQTT_USER"], os.environ.get("MQTT_PASSWORD") or None)
        self.c.will_set(self.base + "/availability", "offline", retain=True)
        self.c.on_connect = self.on_connect
        self.c.on_message = self.on_message

    def on_connect(self, c, userdata, flags, rc, *args):
        log.info("MQTT connected")
        c.subscribe(self.base + "/button/+")
        self.discovery()
        c.publish(self.base + "/availability", "online", retain=True)

    def on_message(self, c, userdata, msg):
        p = msg.topic.rsplit("/", 1)[-1]
        if p in PORTALS:
            log.info("button: refresh %s", p)
            self.todo.add(p)
            self.wake.set()

    def discovery(self):
        avail = [{"topic": self.base + "/availability"}]
        for p, d in PORTALS.items():
            dev = {"identifiers": ["%s_%s" % (self.base, p)], "name": d["device"],
                   "manufacturer": d["manufacturer"], "configuration_url": d["url"]}
            for key, name, unit, dc, icon in d["sensors"]:
                topic = "homeassistant/sensor/%s_%s_%s/config" % (self.base, p, key)
                if not self.enabled[p]:
                    self.c.publish(topic, "", retain=True)
                    continue
                cfg = {"name": name, "unique_id": "%s_%s_%s" % (self.base, p, key), "device": dev,
                       "availability": avail, "state_topic": "%s/%s/state" % (self.base, p),
                       "value_template": "{{ value_json.get('%s') }}" % key, "icon": icon}
                if key == "status":
                    cfg["json_attributes_topic"] = "%s/%s/state" % (self.base, p)
                if unit:
                    cfg["unit_of_measurement"] = unit
                if dc:
                    cfg["device_class"] = dc
                self.c.publish(topic, json.dumps(cfg), retain=True)
            topic = "homeassistant/button/%s_%s_refresh/config" % (self.base, p)
            if self.enabled[p]:
                self.c.publish(topic, json.dumps({
                    "name": "Refresh", "unique_id": "%s_%s_refresh" % (self.base, p), "device": dev,
                    "availability": avail, "command_topic": "%s/button/%s" % (self.base, p),
                    "payload_press": "PRESS", "icon": "mdi:refresh"}), retain=True)
            else:
                self.c.publish(topic, "", retain=True)
        log.info("discovery published (%s)", ", ".join(p for p in PORTALS if self.enabled[p]) or "no portal set")

    def read(self, p):
        cls = Wodociagi if p == "wodociagi" else Podatki
        info = cls(self.o[p + "_login"], self.o[p + "_password"], "/data/%s_cookies.txt" % p).read()
        if info.get("ok"):
            info["status"] = "to pay" if (info.get("to_pay") or 0) > 0 else "ok"
        else:
            info["status"] = "login error" if info.get("login_error") else "error"
        info["updated"] = time.strftime("%Y-%m-%d %H:%M:%S")
        self.paused[p] = bool(info.get("login_error"))
        self.c.publish("%s/%s/state" % (self.base, p), json.dumps(info, ensure_ascii=False), retain=True)
        log.info("%s: %s, to pay %s, next due %s%s", p, info["status"], info.get("to_pay"), info.get("next_due"),
                 (" -- " + info["error"]) if info.get("error") else "")
        if self.paused[p]:
            log.warning("%s: paused after a refused login -- check the login/password, then press Refresh", p)
        return info

    def run(self):
        self.c.connect_async(os.environ.get("MQTT_HOST", "core-mosquitto"), int(os.environ.get("MQTT_PORT", "1883")), 60)
        self.c.loop_start()
        while not self.stop:
            now = time.time()
            todo, self.todo = self.todo, set()
            for p in PORTALS:
                if not self.enabled[p]:
                    continue
                if p in todo or (now >= self.next[p] and not self.paused[p]):
                    self.read(p)
                    self.next[p] = time.time() + max(1.0, float(self.o[p + "_interval_h"])) * 3600
            self.wake.wait(60)
            self.wake.clear()
        self.c.publish(self.base + "/availability", "offline", retain=True)
        self.c.loop_stop()


def main():
    o = load_options()
    logging.basicConfig(level=getattr(logging, str(o["log_level"]).upper(), logging.INFO),
                        format="%(asctime)s %(levelname)s %(message)s")
    app = App(o)
    log.info("start: %s", ", ".join("%s %s" % (p, "on" if app.enabled[p] else "off") for p in PORTALS))

    def bye(*_):
        app.stop = True
        app.wake.set()
    signal.signal(signal.SIGTERM, bye)
    app.run()


if __name__ == "__main__":
    main()
