# Enea - Integracja Home Assistant

[![HACS Custom](https://img.shields.io/badge/HACS-Custom-orange.svg)](https://github.com/hacs/integration)
[![GitHub Release](https://img.shields.io/github/release/paulomac1000/enea-homeassistant.svg)](https://github.com/paulomac1000/enea-homeassistant/releases)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)

Nieoficjalna integracja Home Assistant umożliwiająca pobieranie danych z portalu **Enea e-BOK** (elektroniczne Biuro Obsługi Klienta).

## 📊 Status projektu

> **Projekt po gruntownym sprzątaniu i refaktoryzacji, opublikowany w wersji stabilnej.**
> 
> Integracja działa poprawnie i jest gotowa do użycia. Nie planuję dalszego aktywnego rozwoju (maintenance mode). Zgłoszenia błędów będą rozpatrywane w miarę możliwości.

## ✨ Funkcje

Integracja tworzy następujące sensory:

| Sensor | Opis | Jednostka |
|--------|------|-----------|
| **Saldo konta** | Łączna kwota do zapłaty | PLN |
| **Ostatnia faktura** | Szczegóły najnowszej faktury | PLN |
| **Zużycie energii** | Ostatni odczyt zużycia | kWh |

### Dodatkowe atrybuty

Każdy sensor zawiera rozszerzone atrybuty:

- **Saldo konta**: liczba faktur, lista numerów niezapłaconych faktur
- **Ostatnia faktura**: numer, data, termin płatności, status, data zapłaty
- **Zużycie energii**: okres rozliczeniowy, adres, numer licznika

## 📦 Instalacja

### Przez HACS (zalecane)

1. Otwórz HACS w Home Assistant
2. Kliknij menu (⋮) w prawym górnym rogu
3. Wybierz **"Repozytoria niestandardowe"**
4. Dodaj URL: `https://github.com/paulomac1000/enea-homeassistant`
5. Kategoria: **Integracja**
6. Kliknij **"Dodaj"**
7. Znajdź "Enea" na liście i zainstaluj
8. Uruchom ponownie Home Assistant

### Instalacja ręczna

1. Pobierz najnowszą wersję z [Releases](https://github.com/paulomac1000/enea-homeassistant/releases)
2. Rozpakuj i skopiuj folder `enea` do `config/custom_components/`
3. Uruchom ponownie Home Assistant

## ⚙️ Konfiguracja

1. Przejdź do **Ustawienia** → **Urządzenia i usługi**
2. Kliknij **"+ Dodaj integrację"**
3. Wyszukaj **"Enea"**
4. Wprowadź dane logowania do portalu e-BOK:
   - Adres e-mail
   - Hasło

## 🔄 Częstotliwość aktualizacji

Dane są pobierane automatycznie co **12 godzin**. Jest to wartość optymalna, ponieważ faktury i odczyty w e-BOK aktualizują się rzadko.

## 🔧 Wymagania

- Home Assistant 2024.1.0 lub nowszy
- Python 3.11+
- Aktywne konto w portalu [Enea e-BOK](https://ebok.enea.pl)

## 📝 Przykłady automatyzacji

### Powiadomienie o nowej fakturze

```yaml
automation:
  - alias: "Powiadomienie o nowej fakturze Enea"
    trigger:
      - platform: state
        entity_id: sensor.enea_ostatnia_faktura
    condition:
      - condition: template
        value_template: "{{ trigger.from_state.state != trigger.to_state.state }}"
    action:
      - service: notify.mobile_app
        data:
          title: "Nowa faktura Enea"
          message: >
            Faktura {{ state_attr('sensor.enea_ostatnia_faktura', 'number') }}
            na kwotę {{ states('sensor.enea_ostatnia_faktura') }} PLN.
            Termin płatności: {{ state_attr('sensor.enea_ostatnia_faktura', 'payment_date') }}
```

### Powiadomienie o zaległych płatnościach

```yaml
automation:
  - alias: "Przypomnienie o zaległych płatnościach Enea"
    trigger:
      - platform: numeric_state
        entity_id: sensor.enea_saldo_konta
        above: 0
    action:
      - service: notify.mobile_app
        data:
          title: "Zaległe płatności Enea"
          message: "Do zapłaty: {{ states('sensor.enea_saldo_konta') }} PLN"
```

## 🐛 Rozwiązywanie problemów

### Błąd logowania

- Sprawdź poprawność adresu e-mail i hasła
- Upewnij się, że możesz zalogować się bezpośrednio na [ebok.enea.pl](https://ebok.enea.pl)
- Sprawdź, czy konto nie jest zablokowane

### Brak danych

- Nowe konta mogą nie mieć jeszcze historii faktur
- Dane są aktualizowane co 12 godzin - poczekaj na pierwszy cykl

### Logi

Włącz szczegółowe logowanie w `configuration.yaml`:

```yaml
logger:
  default: info
  logs:
    custom_components.enea: debug
```

## 👥 Autorzy

- **[@paulomac1000](https://github.com/paulomac1000)** - Autor i maintainer
- **Asystent AI (Claude)** - Wsparcie techniczne przy refaktoryzacji

## 📄 Licencja

Ten projekt jest udostępniony na licencji MIT. Zobacz plik [LICENSE](LICENSE) po szczegóły.

## ⚠️ Zastrzeżenia

- To jest **nieoficjalna** integracja, niezwiązana z Enea S.A.
- Działanie zależy od struktury strony e-BOK - zmiany w portalu mogą wymagać aktualizacji integracji
- Używasz na własną odpowiedzialność

---

<p align="center">
  Made with ❤️ for the Home Assistant community
</p>