# Przystań • Valheim

Launcher na macOS i Windows do korzystania ze wspólnych światów Valheima na zmianę lub razem przez Steam. Kod aplikacji i dane gry znajdują się w osobnych repozytoriach. Każda grupa graczy podaje własne prywatne repozytorium zapisów.

## Pierwsze uruchomienie

1. Utwórz prywatne repozytorium na GitHubie, najlepiej z README na gałęzi main. Możesz też użyć istniejącego repozytorium zapisów. Nadaj każdemu graczowi prawo zapisu. Nie używaj repozytorium kodu jako magazynu światów.
2. Zainstaluj Git, Python 3.9+ oraz GitHub CLI. Każda osoba loguje się na własne konto przez `gh auth login --hostname github.com --git-protocol https --web`. Na Windowsie możesz użyć Logowanie.cmd.
3. Uruchom panel. Wklej adres w formacie `https://github.com/organizacja/valheim-saves` lub `organizacja/valheim-saves`. Kliknij **Połącz i pobierz listę**. Bez tokenu w adresie. Połączenie sprawdza widoczność repozytorium i uprawnienia do zapisu, bez wysyłania światów.
4. Jeśli lista jest pusta, utwórz w grze świat lokalny i po zamknięciu Valheima odśwież listę. Dla istniejącego zapisu Steam Cloud zrób kopię, przenieś go przez menu gry do lokalnych zapisów, wczytaj i zapisz w nowym formacie. Następnie wybierz **Udostępnij na GitHubie**. Wszyscy współpracownicy repozytorium będą mieli dostęp do świata.

**Zmień repozytorium** w panelu bocznym pozwala przełączyć grupę. Najpierw zakończ aktywną sesję. Konfiguracja zapisuje jedynie identyfikator repozytorium w `ValheimSync/config.json` pod `~/Library/Application Support` na macOS lub `%USERPROFILE%/AppData/LocalLow` na Windowsie. Pamięć Git, kopie i stan sesji są oddzielne dla każdego repozytorium i świata. Sama gra używa wspólnego katalogu lokalnego dla tej samej nazwy świata. Sprawdź zmiany przed zastąpieniem lokalnego zapisu.

## macOS

W katalogu źródeł uruchom `bash build_mac.sh` (wymagane Xcode Command Line Tools), następnie otwórz Przystan.app. Aplikacja korzysta z WebKit i Pythona. Przystan.command otwiera alternatywny panel w przeglądarce. Opcjonalnie zainstaluj zależności przez `brew install python git gh`.

## Windows

Pobierz ZIP z gałęzi main launchera i rozpakuj cały folder. Po instalacji zależności i zalogowaniu uruchom Przystan.pyw lub `py -3 panel.py`. Panel działa na 127.0.0.1 w oknie Edge lub Chrome, ewentualnie w domyślnej przeglądarce.

```powershell
winget install --id Git.Git -e
winget install --id GitHub.cli -e
winget install --id Python.Python.3.13 -e
```

## Sesje i odzyskiwanie

- **Zarezerwuj i graj** pobiera świat i rezerwuje go dla hosta. W menu gry ręcznie wybierz dokładnie ten sam lokalny świat. Możesz grać solo lub zaznaczyć Start Server i ustawić hasło. Pozostaw launcher otwarty. Po zamknięciu gry poczekaj na potwierdzenie wysyłki.
- **Dołącz do gry** uruchamia Steam bez synchronizacji. Wybierz hosta w menu gry. Host wychodzi ostatni.
- **Sprawdź status** pokazuje rezerwację. Po awarii zamknij grę i użyj na komputerze hosta opcji **Wyślij zapis i zakończ sesję**. Awaryjnie odblokuj tylko po uzgodnieniu z hostem. W repozytorium zostanie wtedy zapis sprzed sesji. Nigdy nie łącz plików dwóch różnych sesji.
- Opcjonalne menu tekstowe Valheim.command / Valheim.cmd korzysta z tej samej konfiguracji. Nowe światy publikuj przez panel.

## Dane

Każdy świat ma osobną gałąź `world/Nazwa` (spacje jako %20). Jej katalog główny przechowuje pliki świata w formacie 42, .gitattributes oraz session.json. Postacie, cache i automatyczne kopie gry pozostają lokalne. Do zmiany stanu służą zwykłe commity i push bez wymuszania. Rezerwacja blokuje tylko zgodne launchery. Nie otwieraj współdzielonego świata poza zarezerwowaną sesją. Historia i lokalne kopie nie są automatycznie czyszczone.

## Testy

`python3 -m unittest -v` używa tymczasowych repozytoriów i danych testowych. Na Macu po kompilacji `Przystan.app/Contents/MacOS/Przystan --check` sprawdza połączenie Swift z Pythonem, a `--smoke` testuje ekran startowy w sesji graficznej.
