# Kraków e-BOK to MQTT

Full description (EN/PL): https://github.com/strzempa/krakow-ebok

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

