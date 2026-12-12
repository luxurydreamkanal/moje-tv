# IPTV systém pre platené CZ/SK kanály

Hotový balík: server, web player, admin panel, správa účtov,
automatická obnova zdrojov. Klient dostane JEDNU URL.

## Rýchly štart (5 minút)

```bash
pip install -r requirements.txt
python -m src.cli harvest     # nájde a overí kanály
python -m src.cli heal        # otestuje, ktoré žijú
python -m src.cli status      # koľko live
python -m src.cli user add --name klient --days 30 --bundle all
python -m src.cli serve       # http://localhost:8090
```

Klient otvorí `http://tvoj-server:8090`, zadá meno a heslo,
klikne na kanál. Admin panel: `http://tvoj-server:8090/admin`
(token v `data/panel.secret`).

## Externé balíčky (R7)

Iba **PyYAML** — interpretuje `config.yaml`. Všetko ostatné
je štandardná knižnica Pythonu (sqlite3, urllib, hmac, http.server).

## CLI

```bash
python -m src.cli harvest          # vynúti objavu zdrojov
python -m src.cli heal             # vynúti health test
python -m src.cli status           # počet live/dead/quarantine
python -m src.cli user add --name Janko --days 30 --bundle sport
python -m src.cli user list
python -m src.cli user revoke Janko
python -m src.cli user extend Janko --days 30
python -m src.cli serve            # HTTP server
python -m src.cli loop             # harvest+heal dokola (pre systemd)
```

## VPS za 30 minút

1. Kúp server: **Hetzner CX22 ~4,5 €/mes** (2 vCPU, 2 GB) alebo
   **Oracle Free** (0 €, AMD 1 GB) alebo **Raspberry Pi doma** (0 € + infra).
2. `ssh root@<ip>`
3. `apt-get update && apt-get install -y git python3-venv`
4. `git clone <tvoj-repo> /opt/iptv-system && cd /opt/iptv-system`
5. `bash deploy/deploy.sh`
6. HTTPS: `cloudflared tunnel --url http://localhost:8090`
   (Cloudflare ti dá verejnú URL s platným certom, zadarmo).
   Alebo Caddy s automatickým certom, ak máš doménu.

## Ako predávať balíky

1. `python -m src.cli user add --name <klient> --days 30 --bundle sport`
2. CLI ti vypíše heslo. Pošli klientovi: URL + meno + heslo.
3. Keď platnosť vyprší, účet automaticky prestane fungovať.
   `user extend` ho predĺži.

## Keď klient hlási, že kanál nefunguje

1. `python -m src.cli status` — ak je live < 5, zdroje odumreli.
2. `python -m src.cli harvest` — nájde čerstvé zdroje.
3. `python -m src.cli heal` — overí, ktoré kanály žijú.
4. Ak konkrétny kanál padá: `python -m src.cli status` ho uvidí
   ako dead. Systém ho zahodí a nájde náhradu pri ďalšom harvest.
5. Ak nič nepomôže, pozri `config.yaml` → `sources.urls` a pridaj
   nový M3U zdroj (napr. z iptv-org).

## Bunky (balíky)

V `config.yaml` → `bundles`. Účet vidí LEN svoj balík.
`all` = všetko. Predaj: basic / sport / film / all.

## Logrotate

Systemd `journalctl -u iptv` rotuje automaticky. Pre vlastné logy
použi `logrotate` s `size 50M`.
