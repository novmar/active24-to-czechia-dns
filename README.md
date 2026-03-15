# Migrace DNS z Active24 na CZECHIA.COM

Nástroj pro import DNS záznamů z BIND zónového souboru (export z Active24/WebSupport) do CZECHIA.COM přes jejich REST API.

> **English version:** [README.en.md](README.en.md)

## Požadavky

- Python 3.8+
- `pip install requests`

## Jak exportovat BIND zónu z Active24/WebSupport

1. Přihlas se do administrace Active24 / WebSupport
2. Jdi do správy DNS záznamů pro danou doménu
3. Najdi možnost **Exportovat zónu** (BIND formát)
4. Stáhni soubor — typicky pojmenovaný `domena.cz-bind.txt`

## Jak získat API token z CZECHIA.COM

1. Přihlas se na [admin.czechia.com](https://admin.czechia.com/)
2. Přejdi do sekce **REST API**
3. Vygeneruj nový **Authorization Token**
4. **Důležité:** API vyžaduje **whitelisting IP adresy** — v administraci musíš přidat IP adresu, ze které budeš API volat
   - Výjimka: TXT záznamy nevyžadují IP whitelisting

## Použití

```bash
# Základní použití (token z env proměnné)
export CZECHIA_API_TOKEN="tvuj-api-token"
python3 setup_dns.py domena.cz-bind.txt

# Dry-run — pouze zobrazí, co by se provedlo
python3 setup_dns.py domena.cz-bind.txt --dry-run

# Smazat existující záznamy před importem
python3 setup_dns.py domena.cz-bind.txt --clear

# Token přes parametr
python3 setup_dns.py domena.cz-bind.txt --token tvuj-api-token

# Explicitní doména (nedetekovat z BIND souboru)
python3 setup_dns.py zonovy-soubor.txt --domain mojedomena.cz

# Bez automatické publikace zóny
python3 setup_dns.py domena.cz-bind.txt --no-publish
```

### Parametry

| Parametr | Popis |
|---|---|
| `bind_file` | Cesta k BIND zónovému souboru |
| `--token TOKEN` | API token (nebo env `CZECHIA_API_TOKEN`) |
| `--domain DOMAIN` | Explicitní zadání domény |
| `--dry-run` | Pouze zobrazí plán, bez volání API |
| `--clear` | Smaže existující záznamy před importem |
| `--no-publish` | Nepublikovat zónu po vytvoření záznamů |

### Podporované typy záznamů

A, AAAA, CNAME, MX, TXT

## Známé limitace API

- **Minimální TTL je 300** — skript automaticky zvýší TTL nižší než 300 na tuto hodnotu
- **CNAME a MX cíle musí končit tečkou** (FQDN) — skript tečku přidá automaticky
- **IP whitelisting** — API vyžaduje přidání IP adresy do whitelistu v administraci (výjimka: TXT záznamy)
- **NS záznamy** se přes API nenastavují — ty spravuje registrátor automaticky

## Příklad

```bash
# Dry-run s ukázkovým souborem
python3 setup_dns.py example.com-bind.txt --dry-run

# Ostrý běh
export CZECHIA_API_TOKEN="tvuj-token"
python3 setup_dns.py mojedomena.cz-bind.txt --clear
```
