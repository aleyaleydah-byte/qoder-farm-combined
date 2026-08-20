#!/usr/bin/env python3
"""Inject new qoder PATs from keys_latest.txt into 9router as providers."""
import json, sys, requests

BASE = "http://127.0.0.1:20128"

def get_existing_pats():
    r = requests.get(f"{BASE}/api/providers")
    r.raise_for_status()
    pats = set()
    for c in r.json().get("connections", []):
        if c.get("provider") == "qoder" and c.get("name"):
            # names like "5 1" or email — can't read apiKey, track by count only
            pass
    return r.json().get("connections", [])

def main():
    keys_file = "/home/ubuntu/qoder-farm/output/keys_latest.txt"
    lines = [l.strip() for l in open(keys_file) if l.strip()]
    # format: email|pwd|pt-token OR just pt-token per line
    new_pats = []
    for l in lines:
        parts = l.split("|")
        tok = parts[-1].strip()
        if tok.startswith("pt-"):
            new_pats.append(tok)
    print(f"Total PATs in file: {len(new_pats)}")

    existing = get_existing_pats()
    qoder_conns = [c for c in existing if c.get("provider") == "qoder"]
    print(f"Existing qoder providers: {len(qoder_conns)}")
    max_priority = max([c.get("priority", 0) or 0 for c in qoder_conns] or [0])
    print(f"Max priority: {max_priority}")

    # inject 5 latest PATs (from this run)
    pats = new_pats[-5:]
    for i, pat in enumerate(pats):
        prio = max_priority + 1 + i
        body = {
            "provider": "qoder",
            "apiKey": pat,
            "name": f"farm{i+1}",
            "priority": prio,
            "isActive": True,
        }
        r = requests.post(f"{BASE}/api/providers", json=body)
        if r.status_code in (200, 201):
            print(f"[OK] {body['name']} prio={prio} -> {r.status_code}")
        else:
            print(f"[FAIL] {body['name']} -> {r.status_code}: {r.text[:200]}")

if __name__ == "__main__":
    main()
