"""e-BOK Wodociągi Miasta Krakowa (ebok.wodociagi.krakow.pl): invoices, amounts, due dates, what is unpaid.

ASP.NET MVC with a cookieless session id in the URL ((S(...))). One login attempt per read; stops on CAPTCHA.
"""
import html
import re
import urllib.parse

from web import CAPTCHA, LoginError, Session, amount, hidden_fields, tables, text

BASE = "https://ebok.wodociagi.krakow.pl"


def session_base(url):
    m = re.match(r"(https://[^/]+(?:/\(S\([^)]*\)\))?)/", url)
    return m.group(1) if m else BASE


def parse_invoices(h):
    """Invoice table: [_, number, issued, due, amount, to pay, remaining, ...]."""
    out = []
    for t in tables(h):
        for r in t:
            if len(r) >= 7 and re.match(r"\d{4}-\d\d-\d\d", r[2] or ""):
                out.append({"number": r[1], "issued": r[2][:10], "due": r[3][:10], "amount": amount(r[4]),
                            "to_pay": amount(r[5]), "remaining": amount(r[6])})
    return out


class Wodociagi:
    def __init__(self, login, password, cookie_file):
        self.login, self.password = login, password
        self.s = Session(cookie_file, timeout=25)

    def _login(self):
        h, url = self.s.req(BASE + "/EBOK/Account/LogOn")
        if CAPTCHA.search(h):
            raise LoginError("the login page shows a CAPTCHA -- not logging in automatically")
        form = re.search(r'(?is)<form[^>]+action="([^"]+)"', h)
        target = urllib.parse.urljoin(url, html.unescape(form.group(1))) if form else url
        fields = hidden_fields(h)
        fields.update({"UserName": self.login, "Password": self.password})
        h, url = self.s.req(target, fields, ref=url)
        if 'name="Password"' in h:
            msg = re.search(r'(?is)class="[^"]*(?:validation-summary|field-validation-error)[^"]*"[^>]*>(.*?)</', h)
            raise LoginError("login refused: " + (text(msg.group(1))[:120] if msg else "no message"))
        return self.s.req(session_base(url) + "/EBOK/Ebok/ListaFaktur?page=0", ref=url)

    def read(self):
        info = {"ok": False, "error": ""}
        try:
            if not self.login or not self.password:
                raise LoginError("login / password not set")
            try:
                h, url = self.s.req(BASE + "/EBOK/Ebok/ListaFaktur?page=0")
            except Exception:
                h, url = "", "LogOn"
            if "LogOn" in url or 'name="Password"' in h:
                info["session"] = "new login"
                h, url = self._login()
            else:
                info["session"] = "reused"
            inv = parse_invoices(h)
            unpaid = [f for f in inv if (f.get("remaining") or 0) > 0]
            info.update({
                "invoices": inv[:24],
                "unpaid": unpaid,
                "to_pay": round(sum(f["remaining"] or 0 for f in unpaid), 2),
                "last_number": inv[0]["number"] if inv else None,
                "last_amount": inv[0]["amount"] if inv else None,
                "last_issued": inv[0]["issued"] if inv else None,
                "last_due": inv[0]["due"] if inv else None,
                "next_due": min((f["due"] for f in unpaid), default=None),
                "ok": True,
            })
        except LoginError as e:
            info["error"], info["login_error"] = str(e)[:200], True
        except Exception as e:
            info["error"] = str(e)[:200]
            info["steps"] = self.s.steps[-6:]
        finally:
            self.s.save()
        return info
