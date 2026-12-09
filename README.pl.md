🇬🇧 [English](README.md) | 🇵🇱 **Polski**

# krakow-ebok — rachunki za wodę i podatki lokalne Krakowa w Home Assistant

Dodatek Home Assistant dla mieszkańców **Krakowa**. Loguje się do dwóch miejskich portali i publikuje, ile i do kiedy trzeba zapłacić, do **MQTT z auto-discovery**:

- **e-BOK Wodociągów Miasta Krakowa** (`ebok.wodociagi.krakow.pl`) — faktury za wodę i ścieki: kwota do zapłaty, terminy, ostatnia faktura.
- **Krakowski Portal Podatnika** (`kpp.um.krakow.pl`) — podatki i opłaty lokalne (podatek od nieruchomości, opłata za odpady…): kwota do zapłaty, najbliższy termin, historia e-płatności.

Każdy portal jest opcjonalny: wpisz tylko te loginy, które masz.

## Instalacja

[![Add repository to Home Assistant](https://my.home-assistant.io/badges/supervisor_add_addon_repository.svg)](https://my.home-assistant.io/redirect/supervisor_add_addon_repository/?repository_url=https%3A%2F%2Fgithub.com%2Fstrzempa%2Fkrakow-ebok)

1. **Ustawienia → Dodatki → Sklep z dodatkami → ⋮ → Repozytoria** → dodaj `https://github.com/strzempa/krakow-ebok`.
2. Zainstaluj **Kraków e-BOK to MQTT**. Potrzebny jest dodatek **Mosquitto broker** (albo ustaw `mqtt_override`).
3. Wpisz login i hasło do jednego lub obu portali i uruchom dodatek.

## Encje

**Wodociągi Kraków e-BOK:** Do zapłaty (zł), Najbliższy termin, Ostatnia faktura — kwota / data wystawienia / termin / numer, Status (`ok` / `to pay` / `login error` / `error`; w atrybutach do 24 ostatnich faktur i niezapłacone). Przycisk: **Odśwież**.

**Krakowski Portal Podatnika:** Do zapłaty (zł), Najbliższy termin, Ostatnia płatność, Zapłacono w tym roku (zł), Dane portalu z dnia, Status (w atrybutach zobowiązania i 12 ostatnich e-płatności). Przycisk: **Odśwież**.

Przykładowe automatyzacje: powiadomienie o nowej fakturze za wodę (zmiana `Last invoice number`) albo przypomnienie 3 dni przed `Next due date`, gdy `To pay` > 0.

## Opcje

| Opcja | Domyślnie | |
|---|---|---|
| `wodociagi_login`, `wodociagi_password` | — | e-BOK Wodociągów; puste = wyłączone |
| `wodociagi_interval_h` | 12 h | jak często czytać |
| `podatki_login`, `podatki_password` | — | Krakowski Portal Podatnika; puste = wyłączone |
| `podatki_interval_h` | 168 h (raz w tygodniu) | podatki zmieniają się rzadko |
| `base_topic` | krakow_ebok | temat MQTT |

## Bezpieczeństwo i ograniczenia

- Hasła są tylko w opcjach dodatku i nigdy nie trafiają do logu.
- **Jedna próba logowania na odczyt.** Gdy portal odrzuci logowanie albo pokaże CAPTCHA, dodatek przestaje próbować w tym portalu, dopóki nie naciśniesz **Odśwież** albo nie uruchomisz dodatku ponownie. Złe hasło nie zablokuje więc konta.
- Portale są używane **tylko do odczytu**: nic nie jest płacone, wysyłane ani zmieniane. Numery kont bankowych są maskowane, zanim cokolwiek zostanie opublikowane.
- Oba portale to nieoficjalne interfejsy stron miasta. Gdy strona się zmieni, dodatek pokaże `error` z krokiem, na którym się zatrzymał, zamiast zgadywać.

## Testy

`python3 krakow_ebok/test_app.py` — bez sieci.

## Support

krakow-ebok jest darmowy i bez reklam. Jeśli oszczędził Ci upomnienia z urzędu za spóźnioną płatność, możesz postawić mi kawę:

[![Buy me a coffee on Ko-fi](https://img.shields.io/badge/Ko--fi-Buy%20me%20a%20coffee-FF5E5B?logo=ko-fi&logoColor=white)](https://ko-fi.com/strzempa)
[![Sponsor on GitHub](https://img.shields.io/badge/GitHub%20Sponsors-%E2%9D%A4-db61a2?logo=githubsponsors&logoColor=white)](https://github.com/sponsors/strzempa)

## Licencja

MIT — zobacz [LICENSE](LICENSE). Projekt niezwiązany z Wodociągami Miasta Krakowa ani Urzędem Miasta Krakowa.
