🇬🇧 **English** | 🇵🇱 [Polski](README.pl.md)

# krakow-ebok — Kraków water bills and local taxes in Home Assistant

A Home Assistant add-on for people living in **Kraków, Poland**. It logs in to two city portals and publishes what you owe and when to **MQTT with auto-discovery**:

- **e-BOK Wodociągi Miasta Krakowa** (`ebok.wodociagi.krakow.pl`) — water and sewage invoices: amount to pay, due dates, the latest invoice.
- **Krakowski Portal Podatnika** (`kpp.um.krakow.pl`) — local taxes and fees (property tax, waste fee…): amount to pay, the nearest due date, e-payment history.

Each portal is optional: fill in only the logins you have.

## Installing

[![Add repository to Home Assistant](https://my.home-assistant.io/badges/supervisor_add_addon_repository.svg)](https://my.home-assistant.io/redirect/supervisor_add_addon_repository/?repository_url=https%3A%2F%2Fgithub.com%2Fstrzempa%2Fkrakow-ebok)

1. **Settings → Add-ons → Add-on store → ⋮ → Repositories** → add `https://github.com/strzempa/krakow-ebok`.
2. Install **Kraków e-BOK to MQTT**. The **Mosquitto broker** add-on is required (or set `mqtt_override`).
3. Enter the login and password for one or both portals and start the add-on.

## Entities

**Wodociągi Kraków e-BOK:** To pay (PLN), Next due date, Last invoice amount / issued / due / number, Status (`ok` / `to pay` / `login error` / `error`; the attributes contain up to 24 latest invoices and the unpaid ones). Button: **Refresh**.

**Krakowski Portal Podatnika:** To pay (PLN), Next due date, Last payment, Paid this year (PLN), Portal data as of, Status (the attributes contain the commitments and the last 12 e-payments). Button: **Refresh**.

Example automations: a notification when a new water invoice appears (watch `Last invoice number`), or a reminder 3 days before `Next due date` while `To pay` > 0.

## Options

| Option | Default | |
|---|---|---|
| `wodociagi_login`, `wodociagi_password` | — | e-BOK Wodociągi; empty = off |
| `wodociagi_interval_h` | 12 h | how often to read |
| `podatki_login`, `podatki_password` | — | Krakowski Portal Podatnika; empty = off |
| `podatki_interval_h` | 168 h (weekly) | taxes change rarely |
| `base_topic` | krakow_ebok | MQTT topic |

## Security and limits

- Passwords live only in the add-on options and are never written to the log.
- **One login attempt per read.** If a portal refuses the login or shows a CAPTCHA, the add-on stops trying that portal until you press **Refresh** or restart the add-on, so a wrong password can't lock your account.
- The portals are used **read-only**: nothing is paid, submitted or changed. Bank account numbers are masked before anything is published.
- Both portals are unofficial interfaces of the city's websites. When a page changes, the add-on reports `error` with the failing step instead of guessing.

## Tests

`python3 krakow_ebok/test_app.py` — no network needed.

## Support

krakow-ebok is free and has no ads. If it saved you a late-payment reminder from the city, you can buy me a coffee:

[![Buy me a coffee on Ko-fi](https://img.shields.io/badge/Ko--fi-Buy%20me%20a%20coffee-FF5E5B?logo=ko-fi&logoColor=white)](https://ko-fi.com/strzempa)
[![Sponsor on GitHub](https://img.shields.io/badge/GitHub%20Sponsors-%E2%9D%A4-db61a2?logo=githubsponsors&logoColor=white)](https://github.com/sponsors/strzempa)

## License

MIT — see [LICENSE](LICENSE). Not affiliated with Wodociągi Miasta Krakowa or the City of Kraków.
