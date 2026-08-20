#!/usr/bin/env python3
"""
QODER DUAL CLAIM v7 - PRO TRIAL + ULTIMATE 200 + QWEN3.8-MAX
Built-in Valid Machine Credentials Generator (on-the-fly)
Order: Ultimate → Pro Trial → Wait 30s → Qwen3.8-Max

Modes:
  --generate    Generate fresh unique machine creds per attempt (binary pipeline)
  --pool        Use pre-generated qoder_creds_10k.json pool (default fallback)

Usage:
    python3 dual_claim.py --pat "pt-XXXXX..." --generate
    python3 dual_claim.py --pat-file pats.txt --generate
    python3 dual_claim.py --pat "pt-XXXXX..." --pool
"""

import sys
import json
import uuid
import time
import random
import argparse
import os
import subprocess
import hashlib
import base64
from datetime import datetime
from pathlib import Path

try:
    import requests
except ImportError:
    print("❌ Install: python3 -m pip install requests")
    sys.exit(1)


# Global proxy manager
current_proxy = None
proxy_list = []
proxy_index = 0


def load_proxies_from_file(filepath):
    """Load multiple proxies from file"""
    global proxy_list
    if not os.path.exists(filepath):
        print(f"❌ Proxy file not found: {filepath}")
        return False

    with open(filepath, 'r') as f:
        for line in f:
            line = line.strip()
            if line and not line.startswith('#'):
                proxy_list.append(line)

    if proxy_list:
        print(f"✅ Loaded {len(proxy_list)} proxies from {filepath}")
        return True
    else:
        print("⚠️  No valid proxies found in file")
        return False


def get_next_proxy():
    """Get next proxy in rotation"""
    global current_proxy, proxy_index

    if not proxy_list:
        return None

    # Round-robin
    current_proxy = proxy_list[proxy_index % len(proxy_list)]
    proxy_index += 1

    print(f"   🔄 Using proxy: {current_proxy[:30]}...")
    return current_proxy


def get_proxies_dict():
    """Get proxies dict for requests"""
    if current_proxy:
        return {
            'http': current_proxy,
            'https': current_proxy
        }
    return None


API_BASE = "https://openapi.qoder.sh"
COSY_VERSION = "1.1.5"
CREDS_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "qoder_creds_10k.json")

ACTIVITY_ID = "ultimate_200_free_invoke"
QWEN38_ACTIVITY_1 = "qwen38_800_invoke"
QWEN38_ACTIVITY_2 = "qwen38_2000_invoke"

# ─── REAL MACHINE IDENTITY PIPELINE ───────────────────────────────────
IDENTITY_DIR = Path(os.environ.get("QODER_IDENTITY_DIR", "/root/scripts/qoder-auto-claim"))
SPOOF_HW_SO = Path(os.environ.get("QODER_SPOOF_SO", str(IDENTITY_DIR / "hooks" / "spoof_hw.so")))
RUNTIME_INFO_BIN = Path(os.environ.get(
    "QODER_RUNTIME_INFO", "/root/scripts/qoder-register/umid/runtime-info-linux-x64"))
LOCALE_CFG_PATH = Path.home() / ".config" / ".locale_cfg"

# Import generate_identity as module
sys.path.insert(0, str(IDENTITY_DIR))
try:
    from generate_identity import generate_identity_linux
    _HAS_GENERATE_IDENTITY = True
except ImportError:
    _HAS_GENERATE_IDENTITY = False

_identity_counter = 0


def _run_runtime_info(identity: dict) -> dict:
    """
    Run runtime-info binary with spoofed hardware via LD_PRELOAD hook.
    Returns: {machineToken, machineType, machineCode, vmInfo}
    """
    env = os.environ.copy()

    # Set all SPOOF_ env vars from generated identity
    for key, val in identity.items():
        if key.startswith("SPOOF_"):
            env[key] = str(val)

    # LD_PRELOAD hook intercepts system calls
    env["LD_PRELOAD"] = str(SPOOF_HW_SO)

    # Clear UMID cache to force fresh identity generation
    if LOCALE_CFG_PATH.exists():
        try:
            LOCALE_CFG_PATH.unlink()
        except:
            pass

    import os as _os
    qemu = "/usr/bin/qemu-x86_64"
    qemu_root = "/tmp/qemu-l"
    cmd = [str(RUNTIME_INFO_BIN)]
    if _os.path.exists(qemu) and _os.uname().machine.startswith("aarch64"):
        cmd = [qemu, "-L", qemu_root, str(RUNTIME_INFO_BIN)]
        env.pop("LD_PRELOAD", None)  # qemu -E injects env; LD_PRELOAD inside guest sysroot
        env["LD_PRELOAD"] = str(SPOOF_HW_SO)
    result = subprocess.run(
        cmd,
        capture_output=True,
        text=True,
        timeout=15,
        env=env,
    )

    if result.returncode != 0:
        raise RuntimeError(
            f"runtime-info exit {result.returncode}: {result.stderr[:200]}")

    output = result.stdout.strip()
    if not output:
        raise RuntimeError("runtime-info returned empty output")

    return json.loads(output)


def generate_fresh_identity(seed=None):
    """
    Generate a fresh machine credential using the REAL spoofing pipeline:
    1. generate_identity.py → SPOOF_MAC, SPOOF_MACHINE_ID, SPOOF_HOSTNAME, etc.
    2. LD_PRELOAD spoof_hw.so → runtime-info reads fake hardware
    3. runtime-info output → real {machineToken, machineType, machineCode}

    Each call produces a UNIQUE set of credentials (valid, not fabricated).
    """
    global _identity_counter
    _identity_counter += 1

    if not seed:
        seed = f"claim_{_identity_counter}_{int(time.time())}_{uuid.uuid4().hex[:8]}"

    if _HAS_GENERATE_IDENTITY and SPOOF_HW_SO.exists() and RUNTIME_INFO_BIN.exists():
        # Step 1: Generate hardware identity
        hw_identity = generate_identity_linux(seed)

        # Step 2+3: Run runtime-info with LD_PRELOAD spoofing
        rt_info = _run_runtime_info(hw_identity)

        creds = {
            'machineToken': rt_info['machineToken'],
            'machineType': rt_info['machineType'],
            'machineCode': rt_info['machineCode'],
            'identity': {
                'hostname': hw_identity['SPOOF_HOSTNAME'],
                'mac': hw_identity['SPOOF_MAC'],
                'machine_id': hw_identity['SPOOF_MACHINE_ID'],
            },
        }
        return creds

    # Fallback: Python-only (fabricated tokens — will be rejected by server)
    return _generate_identity_python_only(seed)


def _generate_identity_python_only(seed: str) -> dict:
    """Fallback: pure Python identity (tokens are fabricated, NOT from binary)."""
    h = hashlib.sha256(seed.encode()).digest()
    rng = random.Random(int.from_bytes(h[:8], 'big'))

    h1 = hashlib.sha256(seed.encode()).hexdigest()
    hostname = "DESKTOP-" + h1[:7].upper()
    mac_bytes = ["02"] + [h1[i:i+2].upper() for i in range(0, 10, 2)]
    mac_address = ":".join(mac_bytes)

    token_body = base64.urlsafe_b64encode(os.urandom(63)).decode('ascii').rstrip('=')

    creds = {
        'machineToken': "P1gA" + token_body[:84],
        'machineType': ''.join(rng.choices('0123456789abcdef', k=18)),
        'machineCode': ''.join(rng.choices('0123456789abcdef', k=8)) + '00' +
                       ''.join(rng.choices('0123456789abcdef', k=8)),
        'identity': {
            'hostname': hostname,
            'mac': mac_address,
            'machine_id': h1[:32],
        },
    }
    return creds


# ─── POOL LOADER ──────────────────────────────────────────────────────

def load_credentials():
    if not os.path.exists(CREDS_FILE):
        print(f"❌ File not found: {CREDS_FILE}")
        print(f"   Taruh qoder_creds_10k.json di folder yang sama")
        sys.exit(1)
    with open(CREDS_FILE) as f:
        creds = json.load(f)
    return creds


def make_headers(creds):
    return {
        'Content-Type': 'application/json',
        'Accept': 'application/json',
        'User-Agent': f'qoder/{COSY_VERSION}',
        'Cosy-Version': COSY_VERSION,
        'Cosy-ClientType': '5',
        'Cosy-MachineOS': 'arm64_mac',
        'Cosy-MachineId': str(uuid.uuid4()),
        'Cosy-MachineToken': creds['machineToken'],
        'Cosy-MachineType': creds['machineType'],
        'Cosy-MachineCode': creds['machineCode'],
    }


def check_ip():
    try:
        resp = requests.get("https://ipapi.co/json/", timeout=10, proxies=get_proxies_dict())
        if resp.status_code == 200:
            data = resp.json()
            is_dc = any(kw in (data.get('org', '') or '').lower()
                       for kw in ['hosting', 'cloud', 'server', 'vps',
                                  'datacenter', 'hetzner', 'digitalocean',
                                  'aws', 'google', 'azure', 'ovh', 'vultr',
                                  'linode', 'contabo', 'tencent'])
            return {
                'ip': data.get('ip'),
                'city': data.get('city'),
                'country': data.get('country_name'),
                'org': data.get('org'),
                'is_datacenter': is_dc
            }
    except:
        pass
    return None


def exchange_token(pat, headers):
    """Exchange PAT -> Job Token"""
    try:
        resp = requests.post(
            f"{API_BASE}/api/v1/jobToken/exchange",
            headers=headers,
            json={"personal_token": pat},
            timeout=15,
            proxies=get_proxies_dict()
        )
        if resp.status_code == 200:
            return resp.json().get('token')
    except:
        pass
    return None


def get_status(auth_headers):
    """Get user plan status"""
    try:
        resp = requests.get(f"{API_BASE}/api/v3/user/status",
                           headers=auth_headers,
                           timeout=15,
                           proxies=get_proxies_dict())
        if resp.status_code == 200:
            return resp.json()
    except:
        pass
    return None


def get_quota(auth_headers):
    """Get quota details"""
    try:
        resp = requests.get(f"{API_BASE}/api/v2/quota/usage",
                           headers=auth_headers,
                           timeout=15,
                           proxies=get_proxies_dict())
        if resp.status_code == 200:
            return resp.json()
    except:
        pass
    return None


def claim_ultimate(auth_headers):
    """Step 1: Try to claim Ultimate 200 free calls"""
    result = {'claimed': False}
    try:
        elig = requests.get(
            f"{API_BASE}/api/v2/activity/claim/eligibility",
            headers=auth_headers,
            timeout=15,
            proxies=get_proxies_dict()
        )
        if elig.status_code == 200:
            data = elig.json().get('data', [])
            result['eligibility'] = data

            for act in data:
                if act.get('activityId') == ACTIVITY_ID and act.get('canClaim'):
                    claim = requests.post(
                        f"{API_BASE}/api/v2/activity/claim?activityId={ACTIVITY_ID}",
                        headers=auth_headers,
                        timeout=15,
                        proxies=get_proxies_dict()
                    )
                    claim_data = claim.json()
                    if claim.status_code == 200 and claim_data.get('code') == 0:
                        result['claimed'] = True
                        result['response'] = claim_data
                    else:
                        result['error'] = claim_data
                    return result

            # Not in eligibility list but try claim anyway
            claim = requests.post(
                f"{API_BASE}/api/v2/activity/claim?activityId={ACTIVITY_ID}",
                headers=auth_headers,
                timeout=15,
                proxies=get_proxies_dict()
            )
            claim_data = claim.json()
            if claim.status_code == 200 and claim_data.get('code') == 0:
                result['claimed'] = True
                result['response'] = claim_data
            else:
                result['error'] = claim_data
    except Exception as e:
        result['error'] = str(e)
    return result


def claim_qwen38(auth_headers):
    """Step 1.5: Try to claim Qwen3.8-Max 800/2000 free calls"""
    result = {'claimed_800': False, 'claimed_2000': False}
    try:
        elig = requests.get(
            f"{API_BASE}/api/v2/activity/claim/eligibility",
            headers=auth_headers,
            timeout=15,
            proxies=get_proxies_dict()
        )
        if elig.status_code == 200:
            data = elig.json().get('data', [])
            result['eligibility'] = data

            for activity_id in [QWEN38_ACTIVITY_1, QWEN38_ACTIVITY_2]:
                for act in data:
                    if act.get('activityId') == activity_id and act.get('canClaim'):
                        claim = requests.post(
                            f"{API_BASE}/api/v2/activity/claim?activityId={activity_id}",
                            headers=auth_headers,
                            timeout=15,
                            proxies=get_proxies_dict()
                        )
                        claim_data = claim.json()
                        if claim.status_code == 200 and claim_data.get('code') == 0:
                            if activity_id == QWEN38_ACTIVITY_1:
                                result['claimed_800'] = True
                                result['response_800'] = claim_data
                            else:
                                result['claimed_2000'] = True
                                result['response_2000'] = claim_data
                        else:
                            if activity_id == QWEN38_ACTIVITY_1:
                                result['error_800'] = claim_data
                            else:
                                result['error_2000'] = claim_data
                        break

            if not result['claimed_800']:
                claim = requests.post(
                    f"{API_BASE}/api/v2/activity/claim?activityId={QWEN38_ACTIVITY_1}",
                    headers=auth_headers,
                    timeout=15,
                    proxies=get_proxies_dict()
                )
                claim_data = claim.json()
                if claim.status_code == 200 and claim_data.get('code') == 0:
                    result['claimed_800'] = True
                    result['response_800'] = claim_data
                else:
                    result['error_800'] = claim_data

            if not result['claimed_2000']:
                claim = requests.post(
                    f"{API_BASE}/api/v2/activity/claim?activityId={QWEN38_ACTIVITY_2}",
                    headers=auth_headers,
                    timeout=15,
                    proxies=get_proxies_dict()
                )
                claim_data = claim.json()
                if claim.status_code == 200 and claim_data.get('code') == 0:
                    result['claimed_2000'] = True
                    result['response_2000'] = claim_data
                else:
                    result['error_2000'] = claim_data

    except Exception as e:
        result['error'] = str(e)
    return result


def check_pro_trial(auth_headers):
    """Step 2: Check if Pro Trial is now active"""
    status = get_status(auth_headers)
    if status:
        plan = status.get('plan', '')
        is_pro = 'PRO_TRIAL' in plan.upper() or 'PRO' in plan.upper()
        return {
            'is_pro': is_pro,
            'plan': plan,
            'email': status.get('email', ''),
            'user_tag': status.get('userTag', ''),
            'quota': status.get('quota', 0),
        }
    return {'is_pro': False, 'error': 'Could not get status'}


def get_creds_for_attempt(mode, pool=None, attempt_index=0):
    """
    Get machine credentials for one attempt.

    mode='generate': Generate fresh unique creds on-the-fly (binary pipeline)
    mode='pool':     Pick random creds from pre-generated pool
    """
    if mode == 'generate':
        seed = f"attempt_{attempt_index}_{int(time.time())}_{uuid.uuid4().hex[:8]}"
        return generate_fresh_identity(seed)
    else:
        return random.choice(pool)


def dual_claim_one_pat(pat, mode, pool=None, max_attempts=5):
    """
    Full dual claim flow for one PAT:
    1. Try Ultimate 200 claim (activity)
    2. Check/trigger Pro Trial activation
    3. If Pro Trial active → Wait 30s → Claim Qwen3.8-Max
    """
    attempts = max_attempts
    if mode == 'pool' and pool:
        attempts = min(max_attempts, len(pool))

    best_result = {
        'ultimate': False,
        'qwen38_800': False,
        'qwen38_2000': False,
        'pro_trial': False,
        'email': '',
        'credits': 0,
    }

    auth_headers = None

    for i in range(1, attempts + 1):
        # Rotate proxy for each attempt if using proxy file
        if proxy_list:
            get_next_proxy()

        # Get creds based on mode
        creds = get_creds_for_attempt(mode, pool, i)
        identity = creds.get('identity', {})
        print(f"\n   [{i}/{attempts}] Machine: {identity.get('hostname','?')} | {identity.get('mac','?')}")
        print(f"      Token: {creds['machineToken'][:22]}...")

        headers = make_headers(creds)

        # Exchange
        job_token = exchange_token(pat, headers)
        if not job_token:
            print(f"      ❌ Exchange failed")
            time.sleep(2)
            continue

        print(f"      ✅ Token OK")

        auth_headers = headers.copy()
        auth_headers['Authorization'] = f'Bearer {job_token}'

        # STEP 1: Try Ultimate claim FIRST
        if not best_result['ultimate']:
            print(f"      🎯 [ULTIMATE] Claiming 200 free calls...")
            ult_result = claim_ultimate(auth_headers)
            if ult_result['claimed']:
                print(f"      ✅ [ULTIMATE] CLAIMED! +200 credits")
                best_result['ultimate'] = True
            else:
                err = ult_result.get('error', {})
                if isinstance(err, dict):
                    print(f"      ⚠️  [ULTIMATE] {err.get('msg', 'Not eligible')}")
                else:
                    print(f"      ⚠️  [ULTIMATE] {err}")

        # STEP 2: Check/Activate Pro Trial
        print(f"      🎯 [PRO TRIAL] Checking...")
        pro_result = check_pro_trial(auth_headers)

        if pro_result.get('is_pro'):
            print(f"      ✅ [PRO TRIAL] ACTIVE! Plan: {pro_result['plan']}")
            best_result['pro_trial'] = True
            best_result['email'] = pro_result.get('email', '')
            best_result['plan'] = pro_result.get('plan', '')
        else:
            print(f"      ⏭️  [PRO TRIAL] Still: {pro_result.get('plan', '?')}")
            best_result['email'] = pro_result.get('email', '')
            best_result['plan'] = pro_result.get('plan', '')

        # If both done, done
        if best_result['ultimate'] and best_result['pro_trial']:
            break

        if best_result['pro_trial']:
            break

        time.sleep(random.uniform(2, 4))

    # STEP 3: If Pro Trial is active, wait 30s then claim Qwen3.8-Max
    if best_result['pro_trial'] and auth_headers and (not best_result['qwen38_800'] or not best_result['qwen38_2000']):
        print(f"\n      ⏳ Waiting 30 seconds for Pro Trial to activate...")
        for remaining in range(30, 0, -1):
            print(f"         {remaining}s...", end='\r')
            time.sleep(1)
        print(f"         Ready!                           ")

        print(f"      🎯 [QWEN3.8-MAX] Claiming 800/2000 free calls...")
        qwen_result = claim_qwen38(auth_headers)

        if qwen_result['claimed_800']:
            print(f"      ✅ [QWEN3.8 800] CLAIMED! +800 credits")
            best_result['qwen38_800'] = True
        else:
            err = qwen_result.get('error_800', {})
            if isinstance(err, dict):
                print(f"      ⚠️  [QWEN3.8 800] {err.get('msg', 'Not eligible')}")
            else:
                print(f"      ⚠️  [QWEN3.8 800] {err}")

        if qwen_result['claimed_2000']:
            print(f"      ✅ [QWEN3.8 2000] CLAIMED! +2000 credits")
            best_result['qwen38_2000'] = True
        else:
            err = qwen_result.get('error_2000', {})
            if isinstance(err, dict):
                print(f"      ⚠️  [QWEN3.8 2000] {err.get('msg', 'Not eligible')}")
            else:
                print(f"      ⚠️  [QWEN3.8 2000] {err}")

    # Get final quota
    if auth_headers:
        quota_data = get_quota(auth_headers)
        if quota_data:
            uq = quota_data.get('userQuota', {})
            best_result['credits'] = uq.get('total', 0)
            best_result['credits_remaining'] = uq.get('remaining', 0)

    return best_result


def main():
    parser = argparse.ArgumentParser(description='Qoder Dual Claim v7 (Built-in Creds Generator)')
    parser.add_argument('--pat', type=str, help='Single PAT')
    parser.add_argument('--pat-file', type=str, help='File with PATs (1 per line)')
    parser.add_argument('--attempts', type=int, default=5, help='Attempts per PAT')
    parser.add_argument('--proxy', type=str, help='Single proxy (http://user:pass@ip:port)')
    parser.add_argument('--proxy-file', type=str, help='File with multiple proxies (one per line)')

    # Mode selection
    mode_group = parser.add_mutually_exclusive_group()
    mode_group.add_argument('--generate', action='store_true',
                           help='Generate fresh unique creds per attempt (binary pipeline)')
    mode_group.add_argument('--pool', action='store_true',
                           help='Use pre-generated qoder_creds_10k.json pool')

    args = parser.parse_args()

    # Determine mode
    if args.generate:
        mode = 'generate'
    elif args.pool:
        mode = 'pool'
    else:
        # Auto-detect: prefer generate if pipeline available, else pool
        if _HAS_GENERATE_IDENTITY and SPOOF_HW_SO.exists() and RUNTIME_INFO_BIN.exists():
            mode = 'generate'
            print("🔧 Auto-detected: Using --generate (binary pipeline available)")
        else:
            mode = 'pool'
            print("📦 Auto-detected: Using --pool (binary pipeline not found)")

    # Handle proxy configuration
    if args.proxy_file:
        load_proxies_from_file(args.proxy_file)
    elif args.proxy:
        global current_proxy
        current_proxy = args.proxy.strip()
        print(f"🔄 Using proxy: {current_proxy[:30]}...")

    if args.proxy or args.proxy_file:
        print(f"\n⚠️  Proxy mode enabled")

    if not args.pat and not args.pat_file:
        parser.error("Specify --pat or --pat-file")

    print()
    print("=" * 65)
    print("  QODER DUAL CLAIM v7.0")
    print("  Pro Trial (300) + Ultimate (200) + Qwen3.8-Max (800/2000)")
    print(f"  Creds mode: {'🔧 GENERATE (on-the-fly, unique per attempt)' if mode == 'generate' else '📦 POOL (pre-generated)'}")
    print("  Order: Ultimate → Pro Trial → Wait 30s → Qwen3.8-Max")
    print("=" * 65)

    # Verify pipeline if generate mode
    if mode == 'generate':
        if not _HAS_GENERATE_IDENTITY:
            print("❌ generate_identity.py not found!")
            sys.exit(1)
        if not SPOOF_HW_SO.exists():
            print(f"❌ spoof_hw.so not found: {SPOOF_HW_SO}")
            sys.exit(1)
        if not RUNTIME_INFO_BIN.exists():
            print(f"❌ runtime-info binary not found: {RUNTIME_INFO_BIN}")
            sys.exit(1)
        print(f"   ✅ Pipeline: generate_identity.py → spoof_hw.so → runtime-info")
        print(f"   ✅ Each attempt = fresh unique machine identity")

    # Load pool if needed
    pool = None
    if mode == 'pool':
        print("\n[1] Loading credentials...")
        pool = load_credentials()
        print(f"   {len(pool)} machine identities loaded")

    # IP Check
    print("\n[2] IP Check...")
    ip_info = check_ip()
    if ip_info:
        print(f"   IP:  {ip_info['ip']}")
        print(f"   Loc: {ip_info.get('city')}, {ip_info.get('country')}")
        print(f"   Org: {ip_info.get('org')}")
        if ip_info.get('is_datacenter'):
            print(f"   ⚠️  DATACENTER IP — trial may not work!")
        else:
            print(f"   ✅ Residential")

    # Get PATs
    pats = []
    if args.pat:
        pats = [args.pat.strip()]
    elif args.pat_file:
        with open(args.pat_file) as f:
            pats = [l.strip() for l in f if l.strip() and not l.startswith('#')]
        print(f"   {len(pats)} PATs loaded")

    print(f"\n[3] Processing {len(pats)} PAT(s)")
    print("=" * 65)

    results = []
    for idx, pat in enumerate(pats, 1):
        print(f"\n{'━' * 65}")
        print(f" PAT {idx}/{len(pats)}: {pat[:30]}...")
        print(f"{'━' * 65}")

        result = dual_claim_one_pat(pat, mode, pool, args.attempts)
        results.append(result)

        # Per-PAT summary
        print(f"\n   ┌─────────────────────────────────┐")
        print(f"   │ 📧 {result.get('email', '?'):30s}│")
        ult = "✅ CLAIMED" if result['ultimate'] else "❌ Failed"
        q8  = "✅ CLAIMED" if result['qwen38_800'] else "❌ Failed"
        q2k = "✅ CLAIMED" if result['qwen38_2000'] else "❌ N/A"
        pro = "✅ ACTIVE" if result['pro_trial'] else "❌ Failed"
        print(f"   │ Ultimate 200:      {ult:14s}│")
        print(f"   │ Qwen3.8 800 calls: {q8:14s}│")
        print(f"   │ Qwen3.8 2000 calls:{q2k:14s}│")
        print(f"   │ Pro Trial:         {pro:14s}│")
        print(f"   │ Credits:           {result.get('credits', 0):<14}│")
        print(f"   └─────────────────────────────────┘")

        if idx < len(pats):
            delay = random.uniform(5, 10)
            print(f"\n   ⏳ Next PAT in {delay:.0f}s...")
            time.sleep(delay)

    # Final summary
    print(f"\n{'=' * 65}")
    print(f" FINAL SUMMARY")
    print(f"{'=' * 65}")
    total = len(results)
    pro_ok = sum(1 for r in results if r['pro_trial'])
    ult_ok = sum(1 for r in results if r['ultimate'])
    q8_ok = sum(1 for r in results if r['qwen38_800'])
    q2k_ok = sum(1 for r in results if r['qwen38_2000'])

    print(f"  Total PATs:           {total}")
    print(f"  Ultimate 200:         {ult_ok}/{total} ✅")
    print(f"  Qwen3.8 800 calls:    {q8_ok}/{total} ✅")
    print(f"  Qwen3.8 2000 calls:   {q2k_ok}/{total} ✅")
    print(f"  Pro Trial:            {pro_ok}/{total} ✅")
    print(f"  Total credits:        {sum(r.get('credits', 0) for r in results)}")
    print(f"{'=' * 65}")


if __name__ == '__main__':
    main()
