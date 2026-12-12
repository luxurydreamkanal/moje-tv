# Ako z toho urobiť TiviMate odkaz — 5 krokov, 3 minúty

Toto je jediné, čo musíš urobiť ty. Veci technické sú hotové, ja som ich pripravil.

## Krok 1 — Vytvor si GitHub účet (ak ho ešte nemáš)
1. Choď na github.com
2. Klikni "Sign up"
3. Zadaj email, si ho, hotovo. Zdarma.

## Krok 2 — Vytvor repozitár
1. Prihlásený na github.com klikni vpravo hore na "+" a vyber "New repository"
2. Názov napíš napríklad: `moje-tv`
3. Nastav "Public" (dôležité — aby TiviMate videl odkaz zadarmo)
4. Klikni zelené tlačidlo "Create repository"

## Krok 3 — Nahraj súbor playlist.m3u
1. Na stránke tvojho nového repozitára klikni "uploading an existing file"
2. Presuň sem súbor `playlist.m3u` (máš ho na počítači)
3. Klikni dole zelené "Commit changes"

## Krok 4 — Nahraj workflow (automatická obnova)
1. V repozitári klikni záložku "Actions"
2. Klikni "I understand my workflows, go ahead and enable them"
3. Klikni "create new workflow" → "set up this workflow"
4. Všetko zmazaj a vlož obsah súboru `.github/workflows/update-playlist.yml`
5. Nahraj aj súbor `refresh_playlist.py` (tým "uploading an existing file" ako v kroku 3)

## Krok 5 — Vezmi si svoju RAW URL do TiviMate
Tvoj odkaz bude vyzerať takto (tvojho používateľa a názov repa si vlož):

    https://raw.githubusercontent.com/TVOJE-MENO/moje-tv/main/playlist.m3u

V TiviMate na sticku:
1. Otvor TiviMate
2. Nastavenia → Prehrávače → Pridať zoznam
3. Vyber "Xtream Codes / M3U playlist"
4. Vlož tú URL zhora
5. Hotovo — kanály sa načítajú, uvidíš ich zoznam triedený podľa žánrov

## Obnova jedným klikom
Keď raz za čas kanály zlyhajú, choď na github.com → tvoj repozitár →
záložka Actions → vľavo "Aktualizuj playlist" → vpravo "Run workflow".
Po 2 minútach je playlist obnovený a TiviMate si ho samo stiahne pri ďalšom otvorení.
