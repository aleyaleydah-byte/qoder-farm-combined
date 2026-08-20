#!/usr/bin/env python3
"""verify_pat.py — batch audit Qoder PATs via jobToken exchange.

Reads PATs from file (PAT-only lines or email|pass|pt- lines — auto-extract).
For each token: POST openapi.qoder.sh/api/v1/jobToken/exchange, report
per-token result + summary box.

Usage:
  python3 verify_pat.py output/keys_latest.txt
  python3 verify_pat.py output/keys_latest.txt --write-good output/keys_valid.txt
"""
import argparse, asyncio, json, sys, time
from pathlib import Path

import aiohttp

Q = "https://openapi.qoder.sh"
EXCHANGE = f"{Q}/api/v1/jobToken/exchange"


def _row(s, w=46):
    return "│ " + s.ljust(w) + " │"


def box(lines, w=46):
    out = ["┌" + "─" * (w + 2) + "┐"]
    out += [_row(l, w) for l in lines]
    out.append("└" + "─" * (w + 2) + "┘")
    return "\n".join(out)


def extract_pat(line: str) -> str | None:
    line = line.strip()
    if not line:
        return None
    if line.startswith("pt-"):
        return line
    if "|" in line:
        parts = line.split("|")
        for p in parts:
            if p.startswith("pt-"):
                return p
    return None


async def check_one(http: aiohttp.ClientSession, pat: str) -> dict:
    t0 = time.time()
    try:
        async with http.post(EXCHANGE, json={"personal_token": pat},
                             timeout=aiohttp.ClientTimeout(total=20)) as r:
            dt = time.time() - t0
            body = await r.text()
            if r.status == 200:
                try:
                    j = json.loads(body)
                except Exception:
                    j = {}
                jt = (j.get("token") or j.get("jobToken") or "")[:14]
                return {"pat": pat, "ok": True, "code": r.status, "ms": int(dt * 1000),
                        "jt": jt, "detail": "valid"}
            # non-200 → invalid
            try:
                j = json.loads(body)
                msg = (j.get("message") or j.get("error") or body[:40])
            except Exception:
                msg = body[:40]
            return {"pat": pat, "ok": False, "code": r.status, "ms": int(dt * 1000),
                    "detail": str(msg)[:40]}
    except Exception as e:
        return {"pat": pat, "ok": False, "code": 0,
                "ms": int((time.time() - t0) * 1000),
                "detail": f"{type(e).__name__}"[:30]}


async def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("file", help="file with PATs (PAT-only or email|pass|pt- lines)")
    ap.add_argument("--write-good", default="", help="write valid PATs here")
    ap.add_argument("--write-bad", default="", help="write invalid PATs here")
    args = ap.parse_args()

    pats = []
    for l in Path(args.file).read_text().splitlines():
        p = extract_pat(l)
        if p and p not in pats:
            pats.append(p)

    print(f"auditing {len(pats)} PATs from {args.file}\n", flush=True)

    results = []
    async with aiohttp.ClientSession() as http:
        for i, pat in enumerate(pats):
            r = await check_one(http, pat)
            results.append(r)
            tag = "✓" if r["ok"] else "✗"
            short = pat[:18] + "…" + pat[-6:]
            if r["ok"]:
                print(f"  [{i+1}/{len(pats)}] {tag} {short}  {r['ms']}ms  jt={r['jt']}", flush=True)
            else:
                print(f"  [{i+1}/{len(pats)}] {tag} {short}  {r['code']}  {r['detail']}", flush=True)

    good = [r for r in results if r["ok"]]
    bad = [r for r in results if not r["ok"]]
    lat = [r["ms"] for r in good] or [0]
    avg = sum(lat) / len(lat)

    print()
    print(box([
        f"AUDIT  {args.file}",
        f"total  {len(pats)}",
        f"valid  {len(good)}  ({100*len(good)/max(1,len(pats)):.0f}%)",
        f"invalid {len(bad)}",
        f"avg    {avg:.0f}ms   min {min(lat)}ms   max {max(lat)}ms",
    ]))

    if bad:
        print("\ninvalid breakdown:")
        from collections import Counter
        c = Counter(f"{r['code'] or r['detail']}" for r in bad)
        for k, v in c.most_common():
            print(f"  {k}: {v}")

    if args.write_good:
        Path(args.write_good).write_text("\n".join(r["pat"] for r in good) + "\n")
        print(f"\nvalid -> {args.write_good} ({len(good)})")
    if args.write_bad:
        Path(args.write_bad).write_text("\n".join(r["pat"] for r in bad) + "\n")
        print(f"invalid -> {args.write_bad} ({len(bad)})")


if __name__ == "__main__":
    asyncio.run(main())
