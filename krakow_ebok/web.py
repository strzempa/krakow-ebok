"""Small HTTP helpers shared by the portals: a cookie-keeping session and HTML-to-text."""
import html
import http.cookiejar
import re
import urllib.parse
import urllib.request

UA = ("Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/131.0 Safari/537.36")
CAPTCHA = re.compile(r"(?i)g-recaptcha|captcha\.(ashx|aspx)|<img[^>]+captcha|name=\"[^\"]*captcha")
# Polish bank account number (NRB) -- never let it leave the add-on
ACCOUNT = re.compile(r"\b\d{2}(?: ?\d{4}){6}\b")


class LoginError(RuntimeError):
    """Login refused or blocked (CAPTCHA). The add-on does not retry until the next scheduled read."""


class Session:
    def __init__(self, cookie_file, timeout=30):
        self.jar = http.cookiejar.LWPCookieJar(cookie_file)
        try:
            self.jar.load(ignore_discard=True, ignore_expires=True)
        except Exception:
            pass
        self.op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(self.jar))
        self.timeout = timeout
        self.steps = []

    def req(self, url, data=None, ref=None):
        self.steps.append(("POST " if data is not None else "GET ") + urllib.parse.urlsplit(url).path)
        h = {"User-Agent": UA, "Accept-Language": "pl-PL,pl;q=0.9", "Accept": "text/html,application/xhtml+xml"}
        if ref:
            h["Referer"] = ref
        if data is not None:
            h["Content-Type"] = "application/x-www-form-urlencoded"
            data = urllib.parse.urlencode(data).encode()
        r = self.op.open(urllib.request.Request(url, data=data, headers=h), timeout=self.timeout)
        return r.read().decode("utf-8", "replace"), r.geturl()

    def save(self):
        try:
            self.jar.save(ignore_discard=True, ignore_expires=True)
        except Exception:
            pass


def text(h):
    h = re.sub(r"(?is)<(script|style)[^>]*>.*?</\1>", " ", h)
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", h))).strip()


def tables(h):
    out = []
    for t in re.findall(r"(?is)<table.*?</table>", h):
        rows = []
        for tr in re.findall(r"(?is)<tr.*?</tr>", t):
            cells = [text(c) for c in re.findall(r"(?is)<t[hd][^>]*>(.*?)</t[hd]>", tr)]
            if any(cells):
                rows.append(cells)
        if rows:
            out.append(rows)
    return out


def hidden_fields(h):
    return {n: html.unescape(v) for n, v in
            re.findall(r'(?is)<input[^>]+type="hidden"[^>]+name="([^"]+)"[^>]+value="([^"]*)"', h)}


def amount(s):
    """'1 234,56 zł' -> 1234.56"""
    try:
        return float(re.sub(r"[^\d,.-]", "", (s or "").replace("\xa0", "")).replace(",", "."))
    except ValueError:
        return None
