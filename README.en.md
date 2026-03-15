# DNS Migration from Active24 to CZECHIA.COM

A tool for importing DNS records from a BIND zone file (exported from Active24/WebSupport) into CZECHIA.COM via their REST API.

> **Česká verze:** [README.md](README.md)

## Requirements

- Python 3.8+
- `pip install requests`

## How to Export a BIND Zone from Active24/WebSupport

1. Log in to your Active24 / WebSupport administration panel
2. Navigate to DNS management for your domain
3. Find the **Export zone** option (BIND format)
4. Download the file — typically named `domain.cz-bind.txt`

## How to Get an API Token from CZECHIA.COM

1. Log in at [admin.czechia.com](https://admin.czechia.com/)
2. Go to the **REST API** section
3. Generate a new **Authorization Token**
4. **Important:** The API requires **IP whitelisting** — you must add the IP address from which you will call the API
   - Exception: TXT records do not require IP whitelisting

## Usage

```bash
# Basic usage (token from env variable)
export CZECHIA_API_TOKEN="your-api-token"
python3 setup_dns.py domain.cz-bind.txt

# Dry-run — only shows what would be done
python3 setup_dns.py domain.cz-bind.txt --dry-run

# Clear existing records before import
python3 setup_dns.py domain.cz-bind.txt --clear

# Token via parameter
python3 setup_dns.py domain.cz-bind.txt --token your-api-token

# Explicit domain (do not detect from BIND file)
python3 setup_dns.py zone-file.txt --domain mydomain.cz

# Without automatic zone publishing
python3 setup_dns.py domain.cz-bind.txt --no-publish
```

### Parameters

| Parameter | Description |
|---|---|
| `bind_file` | Path to the BIND zone file |
| `--token TOKEN` | API token (or set `CZECHIA_API_TOKEN` env var) |
| `--domain DOMAIN` | Override domain name |
| `--dry-run` | Show plan only, no API calls |
| `--clear` | Delete existing records before import |
| `--no-publish` | Do not publish the zone after creating records |

### Supported Record Types

A, AAAA, CNAME, MX, TXT

## Known API Limitations

- **Minimum TTL is 300** — the script automatically raises any TTL below 300 to this value
- **CNAME and MX targets must end with a dot** (FQDN) — the script adds it automatically
- **IP whitelisting** — the API requires adding your IP address to the whitelist in the admin panel (exception: TXT records)
- **NS records** are not set via the API — the registrar manages those automatically

## Example

```bash
# Dry-run with the example file
python3 setup_dns.py example.com-bind.txt --dry-run

# Live run
export CZECHIA_API_TOKEN="your-token"
python3 setup_dns.py mydomain.cz-bind.txt --clear
```
