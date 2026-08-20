#!/usr/bin/env python3
"""One-shot: farm 1 account → verify quota → claim → inject → chat test."""

import json, os, re, subprocess, sys, time
from pathlib import Path

ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT / "lib"))

def sh(cmd, timeout=120):
    r = subprocess.run(cmd, shell=True, capture_output=True, text=True, timeout=timeout, cwd=ROOT)
    return r.stdout, r.stderr, r.returncode

def main():
    N = int(sys.argv[1]) if len(sys.argv) > 1 else 1
    print(f"== Qoder one-shot farm {N} ==")

    # 1. Farm
    out, err, rc = sh(f"cd {ROOT} && timeout 300 python3 scripts/qoder_farm_pat.py -n {N} -w 1 2>&1")
    print(out[-1500:])
    # parse latest tokens
    latest = ROOT / "scripts" / "output" / "keys_latest.txt"
    pats = []
    if latest.exists():
        for line in latest.read_text().splitlines():
            m = re.search(r"(pt-[A-Za-z0-9_-]+)", line)
            if m:
                pats.append(m.group(1))
    if not pats:
        print("NO PATs harvested"); return
    pat = pats[-1]
    print(f"PAT: {pat}")

    # 2. Verify quota via verify_qoder_quota.py
    vq = Path("/home/ubuntu/.hermes/skills/automation/qoder-automation/scripts/verify_qoder_quota.py")
    if vq.exists():
        out, _, _ = sh(f"echo {pat} | python3 {vq}")
        print(out)

    # 3. Claim (dual_claim)
    env = {
        "QODER_IDENTITY_DIR": str(ROOT),
        "QODER_SPOOF_SO": str(ROOT / "hooks/spoof_hw.so"),
        "QODER_RUNTIME_INFO": str(ROOT / "runtime-info-linux-x64"),
    }
    out, err, rc = sh(f"cd {ROOT} && timeout 120 python3 scripts/dual_claim.py --pat {pat} --generate --attempts 2 2>&1", timeout=140)
    print(out[-1200:])

    # 4. Inject 9router
    out, _, _ = sh(f"cd {ROOT} && python3 scripts/inject_9router.py")
    print(out[-800:])

    # 5. Chat test
    key = os.popen("grep -oP 'NINEROUTER_API_KEY=\\K.*' /home/ubuntu/.hermes/.env | head -1").read().strip()
    if key:
        out, _, _ = sh(f"""curl -s -m 30 http://127.0.0.1:20128/v1/chat/completions \
  -H "Content-Type: application/json" -H "Authorization: Bearer {key}" \
  -d '{{"model":"qoder/auto","messages":[{{"role":"user","content":"hi"}}],"stream":false,"max_tokens":20}}'""")
        print("CHAT:", out[:500])

if __name__ == "__main__":
    main()