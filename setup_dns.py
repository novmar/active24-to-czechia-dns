#!/usr/bin/env python3
"""
Import DNS records from a BIND zone file into CZECHIA.COM via their REST API.

Parses a BIND zone file exported from Active24/WebSupport and creates
the corresponding DNS records using the CZECHIA.COM (Zoner) REST API.

Usage:
    python3 setup_dns.py <zone-file.txt> [--token TOKEN] [--dry-run] [--clear]

The CZECHIA_API_TOKEN environment variable can be used instead of --token.
"""

import argparse
import json
import os
import re
import sys
import time
from typing import Dict, List, Optional, Tuple

try:
    import requests
except ImportError:
    print("ERROR: Missing 'requests' module. Install it: pip install requests")
    sys.exit(1)

API_BASE = "https://api.czechia.com"
MIN_TTL = 300  # CZECHIA.COM API minimum


def parse_bind_file(filepath: str, domain_override: Optional[str] = None) -> Tuple[str, List[Dict]]:
    """Parse a BIND zone file and return (domain, records)."""
    records = []  # type: List[Dict]
    domain = domain_override

    with open(filepath) as f:
        lines = f.readlines()

    # Detect domain from SOA record or comment header
    if not domain:
        for line in lines:
            m = re.match(r";\s*BIND db file for\s+(\S+)", line)
            if m:
                domain = m.group(1).rstrip(".")
                break
            m = re.match(r"(\S+)\.\s+.*\bSOA\b", line)
            if m:
                domain = m.group(1).rstrip(".")
                break

    if not domain:
        print("ERROR: Cannot determine domain from file. Use --domain to specify it.")
        sys.exit(1)

    # Parse records (skip SOA and NS)
    for line in lines:
        line = line.strip()
        if not line or line.startswith(";") or line.startswith(")"):
            continue
        if "SOA" in line or "IN  NS" in line or "IN NS" in line:
            continue

        # A records: hostname TTL IN A ip
        m = re.match(r"(\S+)\s+(\d+)\s+IN\s+A\s+(\S+)", line)
        if m:
            records.append({
                "type": "A",
                "hostName": m.group(1),
                "ip": m.group(3),
                "ttl": max(int(m.group(2)), MIN_TTL),
            })
            continue

        # AAAA records: hostname TTL IN AAAA ipv6
        m = re.match(r"(\S+)\s+(\d+)\s+IN\s+AAAA\s+(\S+)", line)
        if m:
            records.append({
                "type": "AAAA",
                "hostName": m.group(1),
                "ip": m.group(3),
                "ttl": max(int(m.group(2)), MIN_TTL),
            })
            continue

        # CNAME records: hostname TTL IN CNAME target
        m = re.match(r"(\S+)\s+(\d+)\s+IN\s+CNAME\s+(\S+)", line)
        if m:
            target = m.group(3)
            if not target.endswith("."):
                target += "."
            records.append({
                "type": "CNAME",
                "hostName": m.group(1),
                "cname": target,
                "ttl": max(int(m.group(2)), MIN_TTL),
            })
            continue

        # MX records: hostname TTL IN MX priority target
        m = re.match(r"(\S+)\s+(\d+)\s+IN\s+MX\s+(\d+)\s+(\S+)", line)
        if m:
            target = m.group(4)
            if not target.endswith("."):
                target += "."
            records.append({
                "type": "MX",
                "hostName": m.group(1),
                "mailServer": target,
                "priority": int(m.group(3)),
                "ttl": max(int(m.group(2)), MIN_TTL),
            })
            continue

        # TXT records: hostname TTL IN TXT "text"
        m = re.match(r'(\S+)\s+(\d+)\s+IN\s+TXT\s+"(.*)"', line)
        if m:
            records.append({
                "type": "TXT",
                "hostName": m.group(1),
                "text": m.group(3),
                "ttl": max(int(m.group(2)), MIN_TTL),
            })
            continue

    return domain, records


def format_record(record: Dict) -> str:
    """Format a record for human-readable output."""
    rec_type = record["type"]
    desc = "{:5s} {:20s}".format(rec_type, record["hostName"])
    if rec_type == "A":
        desc += " -> {}".format(record["ip"])
    elif rec_type == "AAAA":
        desc += " -> {}".format(record["ip"])
    elif rec_type == "CNAME":
        desc += " -> {}".format(record["cname"])
    elif rec_type == "MX":
        desc += " -> {} {}".format(record["priority"], record["mailServer"])
    elif rec_type == "TXT":
        text = record["text"]
        text_short = text[:60] + ("..." if len(text) > 60 else "")
        desc += ' -> "{}"'.format(text_short)
    return desc


def build_payload(record: Dict) -> Dict:
    """Build the API payload from a parsed record."""
    rec_type = record["type"]
    if rec_type == "A":
        return {
            "hostName": record["hostName"],
            "iPv4": record["ip"],
            "ttl": record["ttl"],
            "publishZone": 0,
        }
    elif rec_type == "AAAA":
        return {
            "hostName": record["hostName"],
            "iPv6": record["ip"],
            "ttl": record["ttl"],
            "publishZone": 0,
        }
    elif rec_type == "CNAME":
        return {
            "hostName": record["hostName"],
            "target": record["cname"],
            "ttl": record["ttl"],
            "publishZone": 0,
        }
    elif rec_type == "MX":
        return {
            "hostName": record["hostName"],
            "mailServerName": record["mailServer"],
            "priority": record["priority"],
            "ttl": record["ttl"],
            "publishZone": 0,
        }
    elif rec_type == "TXT":
        return {
            "hostName": record["hostName"],
            "text": record["text"],
            "ttl": record["ttl"],
            "publishZone": 0,
        }
    return {}


def create_record(domain: str, record: Dict, token: str, dry_run: bool = False) -> bool:
    """Create a DNS record via the API. Returns True on success."""
    rec_type = record["type"]
    url = "{}/api/DNS/{}/{}".format(API_BASE, domain, rec_type)
    headers = {
        "authorizationToken": token,
        "Content-Type": "application/json",
    }

    payload = build_payload(record)
    if not payload:
        print("  SKIPPED: Unsupported record type {}".format(rec_type))
        return False

    desc = format_record(record)

    if dry_run:
        print("  [DRY-RUN] POST {}".format(url))
        print("    {}".format(desc))
        print("    Payload: {}".format(json.dumps(payload, ensure_ascii=False)))
        return True

    print("  Creating: {} ... ".format(desc), end="", flush=True)
    try:
        resp = requests.post(url, headers=headers, json=payload, timeout=30)
        if 200 <= resp.status_code < 300:
            print("OK")
            return True
        else:
            print("ERROR {}: {}".format(resp.status_code, resp.text))
            return False
    except requests.RequestException as e:
        print("ERROR: {}".format(e))
        return False


def clear_existing_records(domain: str, token: str, dry_run: bool = False) -> None:
    """Delete all existing DNS records for the domain."""
    url = "{}/api/DNS/{}".format(API_BASE, domain)
    headers_plain = {"authorizationToken": token}
    headers_json = {
        "authorizationToken": token,
        "Content-Type": "application/json",
    }

    if dry_run:
        print("[DRY-RUN] Would clear all existing records for {}".format(domain))
        return

    print("Fetching existing records for {} ...".format(domain))
    try:
        resp = requests.get(url, headers=headers_plain, timeout=30)
        if resp.status_code >= 300:
            print("ERROR fetching records: {}: {}".format(resp.status_code, resp.text))
            return
        current = resp.json()
    except requests.RequestException as e:
        print("ERROR fetching records: {}".format(e))
        return

    type_map = {
        "aRecords": "A",
        "aaaaRecords": "AAAA",
        "cnameRecords": "CNAME",
        "mxRecords": "MX",
        "txtRecords": "TXT",
        "srvRecords": "SRV",
        "caaRecords": "CAA",
        "tlsaRecords": "TLSA",
    }

    deleted = 0
    for key, rtype in type_map.items():
        recs = current.get(key) or []
        for rec in recs:
            del_url = "{}/api/DNS/{}/{}".format(API_BASE, domain, rtype)
            try:
                resp = requests.delete(del_url, headers=headers_json, json=rec, timeout=30)
                status = "OK" if resp.status_code < 300 else "ERROR {}: {}".format(resp.status_code, resp.text)
                print("  Deleting {} {}: {}".format(rtype, rec.get("hostName", "?"), status))
                deleted += 1
            except requests.RequestException as e:
                print("  Deleting {} {}: ERROR: {}".format(rtype, rec.get("hostName", "?"), e))

    print("Deleted {} existing records.\n".format(deleted))


def publish_zone(domain: str, token: str, dry_run: bool = False) -> bool:
    """Publish the zone to DNS servers."""
    url = "{}/api/DNS/{}/Publish".format(API_BASE, domain)
    headers = {"authorizationToken": token}

    if dry_run:
        print("\n[DRY-RUN] POST {}".format(url))
        return True

    print("\nPublishing zone {} ... ".format(domain), end="", flush=True)
    try:
        resp = requests.post(url, headers=headers, timeout=30)
        if 200 <= resp.status_code < 300:
            print("OK")
            return True
        else:
            print("ERROR {}: {}".format(resp.status_code, resp.text))
            return False
    except requests.RequestException as e:
        print("ERROR: {}".format(e))
        return False


def main():
    # type: () -> None
    parser = argparse.ArgumentParser(
        description="Import DNS records into CZECHIA.COM from a BIND zone file."
    )
    parser.add_argument("bind_file",
                        help="Path to BIND zone file (e.g. example.com-bind.txt)")
    parser.add_argument("--token", default=os.environ.get("CZECHIA_API_TOKEN", ""),
                        help="API token (or set CZECHIA_API_TOKEN env var)")
    parser.add_argument("--domain",
                        help="Override domain name (instead of detecting from file)")
    parser.add_argument("--dry-run", action="store_true",
                        help="Show what would be done without calling the API")
    parser.add_argument("--clear", action="store_true",
                        help="Delete all existing records before importing")
    parser.add_argument("--no-publish", action="store_true",
                        help="Do not publish the zone after creating records")
    args = parser.parse_args()

    if not args.token and not args.dry_run:
        print("ERROR: Provide an API token via --token or CZECHIA_API_TOKEN env var")
        print()
        print("How to get a token:")
        print("  1. Log in at https://admin.czechia.com/")
        print("  2. Go to 'REST API' section")
        print("  3. Generate/copy the Authorization Token")
        print("  4. Note: The API requires IP whitelisting —")
        print("     you must add your IP address in the admin panel")
        print("     (exception: TXT records do not require IP whitelisting)")
        sys.exit(1)

    # Parse BIND file
    domain, records = parse_bind_file(args.bind_file, args.domain)
    print("Domain: {}".format(domain))
    print("Records: {}".format(len(records)))
    print()

    # Clear existing records if requested
    if args.clear:
        clear_existing_records(domain, args.token, args.dry_run)

    # Create records
    print("Creating DNS records:")
    ok_count = 0
    err_count = 0
    for record in records:
        if create_record(domain, record, args.token, args.dry_run):
            ok_count += 1
        else:
            err_count += 1

    print("\nCreated: {}, Errors: {}".format(ok_count, err_count))

    # Publish zone
    if not args.no_publish and err_count == 0:
        publish_zone(domain, args.token, args.dry_run)
    elif err_count > 0:
        print("Zone was NOT published due to errors.")


if __name__ == "__main__":
    main()
