"""Krakowski Portal Podatnika (kpp.um.krakow.pl): local taxes and fees to pay, due dates, e-payment history.

Liferay login form; the data portlets are Vaadin 8 apps, so the data comes only in the reply to the
`browserDetails` request (UIDL JSON). One login attempt per read; stops on CAPTCHA.
Bank account numbers are masked before anything is published.
"""
import html
import json
import re
import time
import urllib.parse

from web import ACCOUNT, CAPTCHA, LoginError, Session, hidden_fields, text

BASE = "https://kpp.um.krakow.pl"
COMMITMENTS = BASE + "/group/portal-podatnika/moje-zobowiazania"
PAYMENTS = BASE + "/group/portal-podatnika/eplatnosci"
LP = "_com_liferay_login_web_portlet_LoginPortlet_"


def pl_amount(t):
    try:
        return float(t.replace(" ", "").replace("\xa0", "").replace(",", "."))
    except (ValueError, AttributeError):
        return None


def collect_strings(x, out):
    if isinstance(x, str):
        if 0 < len(x) < 300:
            out.append(ACCOUNT.sub("[account]", x))
    elif isinstance(x, dict):
        for v in x.values():
            collect_strings(v, out)
    elif isinstance(x, list):
        for v in x:
            collect_strings(v, out)


def caption_rows(strings):
    """Vaadin grid cells rendered as <div class='column-caption'>K</div><div class='column-value'>V</div>."""
    rows, cur = [], None
    for k, v in re.findall(r"<div class='column-caption'>([^<]*)</div><div class='column-value'>([^<]*)</div>",
                           "\n".join(strings)):
        if cur is None or k in cur:
            cur = {}
            rows.append(cur)
        cur[k] = "[account]" if "Rachunku" in k else html.unescape(v).strip()
    return rows


def parse_commitments(strings):
    """Flat list of strings after the table header -> [{name, due, amount}]."""
    header = {"Nazwa zobowiązania", "Termin płatności", "Suma kwot zobowiązania", "Opłać zobowiązanie"}
    try:
        i0 = max(i for i, x in enumerate(strings) if x in header) + 1
    except ValueError:
        i0 = 0
    data = [x for x in strings[i0:]
            if (not x.startswith("Ostatnia aktualizacja") and not re.match(r"^[\d.]+%$", x)
                and not re.match(r"^[\w\-.:/#]+$", x))
            or re.match(r"^\d{4}-\d{2}-\d{2}$", x) or re.match(r"^-?[\d \xa0]+,\d\d$", x)]
    out, cur = [], None
    for x in data:
        if re.match(r"^\d{4}-\d{2}-\d{2}", x):
            if cur is not None:
                cur["due"] = x[:10]
        elif re.match(r"^-?[\d \xa0]+,\d\d$", x):
            if cur is not None and "amount" not in cur:
                cur["amount"] = pl_amount(x)
        elif len(x) > 3:
            cur = {"name": x[:60]}
            out.append(cur)
    return [c for c in out if "amount" in c or "due" in c]


class Podatki:
    def __init__(self, login, password, cookie_file):
        self.login, self.password = login, password
        self.s = Session(cookie_file)

    def logged_in(self, h, url):
        return "/login" not in urllib.parse.urlsplit(url).path and LP + "password" not in h

    def _login(self, h, url):
        if CAPTCHA.search(h):
            raise LoginError("the login page shows a CAPTCHA -- not logging in automatically")
        f = (re.search(r'(?is)<form[^>]+action="([^"]*login[^"]*)"[^>]*method="post"[^>]*>(.*?)</form>', h)
             or re.search(r'(?is)<form[^>]+method="post"[^>]+action="([^"]*login[^"]*)"[^>]*>(.*?)</form>', h))
        if not f:
            raise RuntimeError("login form not found")
        fields = hidden_fields(f.group(2))
        fields[LP + "login"] = self.login
        fields[LP + "password"] = self.password
        fields.setdefault(LP + "redirect", "/group/portal-podatnika/moje-zobowiazania")
        h, url = self.s.req(urllib.parse.urljoin(url, html.unescape(f.group(1))), fields, ref=url)
        if not self.logged_in(h, url):
            msg = re.search(r'(?is)class="[^"]*alert[^"]*"[^>]*>(.*?)</div>', h)
            raise LoginError("login refused: " + (text(msg.group(1))[:150] if msg else "no message"))
        if "moje-zobowiazania" not in url:
            h, url = self.s.req(COMMITMENTS, ref=url)
        return h, url

    def vaadin(self, h, page):
        res = []
        for app, cfg in re.findall(r"(?s)initApplication\(\s*\"([^\"]+)\"\s*,\s*(\{.*?\})\s*\);", h):
            bd = re.search(r'"browserDetailsUrl"\s*:\s*"([^"]+)"', cfg)
            if not bd:
                continue
            bu = re.sub(r"\\x([0-9a-fA-F]{2})", lambda m: chr(int(m.group(1), 16)),
                        html.unescape(bd.group(1)).replace("\\/", "/"))
            now = int(time.time() * 1000)
            hh, _ = self.s.req(urllib.parse.urljoin(page, bu), {
                "v-browserDetails": "1", "theme": "", "v-appId": app, "v-sh": "1080", "v-sw": "1920",
                "v-cw": "1600", "v-ch": "900", "v-curdate": str(now), "v-tzo": "-60", "v-dstd": "60",
                "v-rtzo": "-60", "v-dston": "false", "v-vw": "1600", "v-vh": "900", "v-loc": page,
                "v-wn": app + "-0.1"}, ref=page)
            j = json.loads(hh)
            u = json.loads(j["uidl"]) if isinstance(j, dict) and "uidl" in j else j
            strings = []
            collect_strings(u, strings)
            res.append({"app": app, "strings": strings, "rows": caption_rows(strings)})
        return res

    def read(self):
        info = {"ok": False, "error": ""}
        try:
            if not self.login or not self.password:
                raise LoginError("login / password not set")
            h, url = self.s.req(COMMITMENTS)
            if self.logged_in(h, url):
                info["session"] = "reused"
            else:
                info["session"] = "new login"
                h, url = self._login(h, url)
            strings = [x for v in self.vaadin(h, COMMITMENTS) for x in v["strings"]]
            info["portal_updated"] = next((m.group(1) for x in strings
                                           for m in [re.search(r"podatków i opłat: (\S+ \S+)", x)] if m), None)
            com = parse_commitments(strings)
            info["commitments"] = com[:20]
            info["to_pay"] = round(sum(c.get("amount") or 0 for c in com), 2)
            info["next_due"] = min((c["due"] for c in com if c.get("due")), default=None)

            h2, _ = self.s.req(PAYMENTS, ref=COMMITMENTS)
            pay = [{"date": r.get("Data", "")[:10], "amount": pl_amount(r.get("Kwota", "")),
                    "title": r.get("Tytuł", "")[:40], "status": r.get("Status", "")}
                   for v in self.vaadin(h2, PAYMENTS) for r in v["rows"]]
            info["payments"] = pay[:12]
            done = [p for p in pay if p["status"].lower().startswith("zatwierdz")]
            info["last_payment"] = done[0]["date"] if done else None
            year = time.strftime("%Y")
            info["paid_this_year"] = round(sum(p["amount"] or 0 for p in done if p["date"].startswith(year)), 2)
            info["ok"] = True
        except LoginError as e:
            info["error"], info["login_error"] = str(e)[:200], True
        except Exception as e:
            info["error"] = str(e)[:200]
            info["steps"] = self.s.steps[-6:]
        finally:
            self.s.save()
        return info
