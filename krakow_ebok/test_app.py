"""Offline tests (no network): parsers, account masking, pause after a refused login. Run: python3 test_app.py"""
import json
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import app  # noqa: E402
import podatki  # noqa: E402
import wodociagi  # noqa: E402
from web import amount  # noqa: E402

INVOICES = """<table><tr><th>#</th><th>Numer</th><th>Data</th><th>Termin</th><th>Kwota</th><th>Do zapłaty</th><th>Pozostało</th></tr>
<tr><td>1</td><td>F/2026/12/001</td><td>2026-12-01</td><td>2026-12-15</td><td>312,40 zł</td><td>312,40 zł</td><td>312,40 zł</td></tr>
<tr><td>2</td><td>F/2026/10/001</td><td>2026-10-01</td><td>2026-10-15</td><td>1 290,00 zł</td><td>0,00 zł</td><td>0,00 zł</td></tr></table>"""


class FakeMQTT:
    def __init__(self):
        self.msgs = {}

    def publish(self, topic, payload, retain=False):
        self.msgs[topic] = payload


class Test(unittest.TestCase):
    def test_amount(self):
        self.assertEqual(amount("1 290,00 zł"), 1290.0)
        self.assertIsNone(amount(""))

    def test_invoices(self):
        inv = wodociagi.parse_invoices(INVOICES)
        self.assertEqual(len(inv), 2)
        self.assertEqual(inv[0]["remaining"], 312.4)
        self.assertEqual(inv[1]["amount"], 1290.0)

    def test_commitments_and_masking(self):
        strings = []
        podatki.collect_strings({"a": ["Nazwa zobowiązania", "Termin płatności", "Suma kwot zobowiązania",
                                       "Opłać zobowiązanie", "Podatek od nieruchomości - rata IV", "2026-11-15",
                                       "123,00", "Opłata za odpady - grudzień", "2026-12-10", "105,00",
                                       "Wpłać na 12 3456 7890 1234 5678 9012 3456"]}, strings)
        self.assertTrue(any("[account]" in s for s in strings))
        self.assertFalse(any("3456 7890" in s for s in strings))
        com = podatki.parse_commitments(strings)
        self.assertEqual([c["amount"] for c in com], [123.0, 105.0])
        self.assertEqual(com[1]["due"], "2026-12-10")
        rows = podatki.caption_rows(["<div class='column-caption'>Data</div><div class='column-value'>2026-11-10 10:00</div>"
                                     "<div class='column-caption'>Numer Rachunku</div><div class='column-value'>x</div>"])
        self.assertEqual(rows[0]["Numer Rachunku"], "[account]")

    def test_pause_after_refused_login(self):
        o = dict(app.DEFAULTS, wodociagi_login="u", wodociagi_password="p")
        a = app.App(o)
        a.c = FakeMQTT()
        a.discovery()
        self.assertIn("homeassistant/sensor/krakow_ebok_wodociagi_to_pay/config", a.c.msgs)
        self.assertEqual(a.c.msgs["homeassistant/sensor/krakow_ebok_podatki_to_pay/config"], "")

        class Refused:
            def __init__(self, *args):
                pass

            def read(self):
                return {"ok": False, "error": "login refused", "login_error": True}
        orig, app.Wodociagi = app.Wodociagi, Refused
        try:
            info = a.read("wodociagi")
        finally:
            app.Wodociagi = orig
        self.assertEqual(info["status"], "login error")
        self.assertTrue(a.paused["wodociagi"])
        self.assertEqual(json.loads(a.c.msgs["krakow_ebok/wodociagi/state"])["status"], "login error")


if __name__ == "__main__":
    unittest.main(verbosity=2)
