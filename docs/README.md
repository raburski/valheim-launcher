# Przystań

Wspólne światy Valheima na macOS i Windows. Każdy gracz może zostać hostem. Launcher pobiera świat przed grą i wysyła zmiany po jej zamknięciu.

## Uruchomienie

Pobierz ZIP z gałęzi `main` i rozpakuj cały katalog. Na każdym komputerze zainstaluj Python 3.9 lub nowszy, Git i GitHub CLI. Użyj własnego konta GitHub.

| System | Logowanie do GitHuba | Otwórz w katalogu głównym |
| --- | --- | --- |
| macOS | `gh auth login --hostname github.com --git-protocol https --web` | **Przystan.app** |
| Windows | `scripts/Logowanie.cmd` | **Przystan Windows.pyw** |

Mac korzysta z WebKit. Pakiet dla Apple Silicon i Intela jest podpisany lokalnie, bez notaryzacji Apple. Jeśli macOS blokuje pobraną aplikację, możesz zbudować ją lokalnie lub skorzystać z `scripts/Przystan.command`. Windows otwiera panel w Edge, Chrome lub domyślnej przeglądarce. Zostaw folder `src` obok pliku .pyw. Jeśli Windows nie rozpoznaje rozszerzenia, uruchom `py -3 src/panel.py`.

<details>
<summary>Instalacja zależności</summary>

macOS z Homebrew

```sh
brew install python git gh
```

Windows z WinGet

```powershell
winget install --id Git.Git -e
winget install --id GitHub.cli -e
winget install --id Python.Python.3.13 -e
```
</details>

## Pierwszy świat

1. Przygotuj osobne prywatne repozytorium na GitHubie, najlepiej z README na gałęzi main. Nadaj graczom prawo zapisu.
2. Wpisz w panelu adres repozytorium zapisów lub `właściciel/nazwa` i kliknij **Połącz**. Adres w prawym górnym rogu pozwala później zmienić repozytorium.
3. Wybierz lokalny świat i kliknij **Udostępnij**. Jeśli korzystasz ze Steam Cloud, najpierw zrób kopię i przenieś świat do zapisów lokalnych w grze. Wczytaj go, zapisz, zamknij grę i odśwież listę. Pozostałe osoby zobaczą świat po odświeżeniu.

## Gra i odzyskiwanie

- **Zarezerwuj i graj** pobiera wskazany świat. W menu Valheima wybierz ten sam świat. Aby grać razem, włącz Start Server i ustaw hasło. Host wychodzi ostatni i czeka na potwierdzenie wysłania zapisu.
- **Dołącz do gry** otwiera Valheim. Wybierz hosta w menu znajomych. **Graj** dla świata lokalnego lub Steam Cloud pomija GitHub.
- Po otwarciu panelu i odświeżeniu listy aplikacja sprawdza rezerwacje w tle, pobierając tylko plik session.json każdego świata. **Sprawdź zapis** pobiera pełny zapis z GitHuba, sprawdza pliki i pokazuje numer wersji. Przy błędzie odczytu rezerwacji użyj **Sprawdź sesję**. Kreska oznacza brak danych. Rezerwacja nie gwarantuje, że serwer już działa.
- Po awarii zamknij grę i na komputerze hosta wybierz **Sprawdź sesję** i **Wyślij zapis**. **Odblokuj awaryjnie** zostawia na GitHubie stan sprzed sesji. Używaj tylko po uzgodnieniu z hostem, gdy nie ma zmian do wysłania.

## Pliki i rozwój

Każdy świat ma gałąź `world/Nazwa` z plikami świata w formacie 42 i rezerwacją w `session.json`. Nie otwieraj świata poza zarezerwowaną sesją. Postacie, cache i kopie gry pozostają lokalne. Historia i lokalne kopie nie są automatycznie usuwane.

Konfiguracja leży w `ValheimSync/config.json` w `~/Library/Application Support` na macOS lub `%USERPROFILE%/AppData/LocalLow` na Windowsie. Katalogi sesji i kopii są osobne dla każdego repozytorium. Gra używa jednej lokalnej kopii świata o danej nazwie.

Kod edytuj w `src`. Po zmianach uruchom na Macu `bash scripts/build_mac.sh` z katalogu głównego (wymagane Xcode Command Line Tools). Skrypt odtwarza pakiet .app wraz z zasobami. Dołącz aktualny pakiet do commita. Tryb tekstowy jest w `scripts/Valheim.command` i `scripts/Valheim.cmd`.

```sh
PYTHONPATH=src python3 -m unittest discover -s tests -v
node tests/panel.test.js
Przystan.app/Contents/MacOS/Przystan --check
```
