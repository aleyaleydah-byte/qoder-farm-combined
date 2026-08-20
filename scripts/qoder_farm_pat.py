#!/usr/bin/env python3
"""qoder_farm_pat.py — Qoder mass farm → Personal Access Token (pt-...).

PURE HTTP, no browser. Chain:
  emailnator (gmail alias) → aliyun captcha (local :8877, scene 1r7eif79x)
  → POST /verificationCodes → poll OTP (font-size:40px cell; hex colors are decoys)
  → POST /api/v1/users → session cookies
  → POST /api/v1/me/personal-access-tokens → pt-...

box-progress-ui: banner + 5-box progress + fail box mini + START box.
Interactive prompts: berapa akun / workers / proxy (y/N). CLI flags override.

Usage:
  python3 qoder_farm_pat.py                          # interactive
  python3 qoder_farm_pat.py -n 50 -w 4               # non-interactive
  python3 qoder_farm_pat.py -n 50 -w 4 --proxies proxies.txt
Output:
  output/keys_YYYYMMDD_HHMMSS.txt   (email|password|pt-token per line)
  output/keys_latest.txt            (rolling append)
"""
import argparse, asyncio, base64, hashlib, html as htmllib, json, os, random, re, string, sys, time
from datetime import datetime, timezone
from pathlib import Path

import aiohttp
import requests as preq  # fallback only
from curl_cffi import requests as creq

sys.path.insert(0, str(Path(__file__).parent / ".." / "lib"))
sys.path.insert(0, str(Path(__file__).parent))
from mail_tm import EmailNator  # noqa: E402

SOLVER = os.getenv("SOLVER_URL", "http://127.0.0.1:8877/solve")
SOLVER_HEALTH = os.getenv("SOLVER_HEALTH_URL", "http://127.0.0.1:8877/health")
SCENE_ID, PREFIX, REGION = "1r7eif79x", "13lbkb5", "sgp"
Q = "https://qoder.com"
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/133.0.0.0 Safari/537.36")
OUT = Path(__file__).parent / "output"
OUT.mkdir(exist_ok=True)
LATEST = OUT / "keys_latest.txt"
PAT_EXP = 1817657999999  # 2027-07, matches web UI default
_DIR = os.path.dirname(os.path.abspath(__file__))

BASE_H = {
    "User-Agent": UA, "Accept": "application/json, text/plain, */*",
    "Content-Type": "application/json",
    "X-Csrf-Token": "_echo_csrf_using_sec_fetch_site_",
    "X-Requested-With": "XMLHttpRequest", "Bx-V": "2.5.35",
    "Origin": Q, "Referer": f"{Q}/users/sign-up",
    "Sec-Fetch-Site": "same-origin", "Sec-Fetch-Mode": "cors", "Sec-Fetch-Dest": "empty",
    "sec-ch-ua": '"Google Chrome";v="133", "Chromium";v="133", "Not-A.Brand";v="24"',
    "sec-ch-ua-mobile": "?0", "sec-ch-ua-platform": '"Windows"',
    "Accept-Language": "en-US,en;q=0.9",
}

# ─── box UI (box-progress-ui standard) ──────────────────────────────────
BW = 44
_box_active = False
_box_lines = 0
_last_ui = 0.0
try:
    _tty = bool(sys.stdout.isatty())
except Exception:
    _tty = False

BANNER = r"""
febfrmn
****   
    ***
       
       
  *    
       
     * 
 *    *
*  *   
       
       
    *  
┌──────────────────────────────────────────────┐
│  qoder farm · mass PAT harvest               │
│  support: https://saweria.co/febfrmn         │
└──────────────────────────────────────────────┘
"""


def _row(s):
    return "│ " + s + " " * max(0, BW - len(s)) + " │"


def print_status_box(ok, fail, total, *, started_ts, in_flight=0, last="", final=False, fails=None):
    global _box_active, _box_lines
    wall = max(0.001, time.time() - started_ts)
    wall_s = f"{wall:.0f}s" if wall < 60 else f"{wall/60:.1f}m"
    rate = float(ok) / (wall / 60.0) if wall >= 1 else 0.0
    head = "DONE" if final else "FARM"
    boxes = [
        ("OK", str(ok), 10),
        ("FAIL", str(fail), 10),
        ("RATE", f"{rate:.1f}/m", 12),
        ("WALL", wall_s, 10),
        ("LAST", f"{head} {last[:20]}", 30),
    ]
    rows = ["", "", "", ""]
    for label, val, w in boxes:
        inner = w - 2
        b = [
            "┌" + "─" * inner + "┐",
            "│" + label.center(inner) + "│",
            "│" + val.center(inner) + "│",
            "└" + "─" * inner + "┘",
        ]
        for i in range(4):
            rows[i] += b[i] + " "
    lines = rows + _build_fail_lines(fails or [])
    body = "\n".join(lines)
    try:
        tty = bool(sys.stdout.isatty())
    except Exception:
        tty = False
    if final or not tty:
        if _box_active and _box_lines > 0:
            print(flush=True)
        print(body, flush=True)
        _box_active = False
        _box_lines = 0
        return
    if _box_active and _box_lines > 0:
        sys.stdout.write(f"\033[{_box_lines}A")
        sys.stdout.write("\033[J")
    print(body, end="", flush=True)
    sys.stdout.write("\n")
    _box_active = True
    _box_lines = len(lines)


def _build_fail_lines(fails):
    if not fails:
        return []
    w = 30
    out = []
    for f in fails[-5:]:
        t = time.strftime("%H:%M", time.localtime(f.get("ts", time.time())))
        prov = (f.get("provider", "?") or "?")[:8]
        err = (f.get("err", "") or "")[:13]
        content = f"✗ {prov} {err} {t}"[:w]
        out.append("┌" + "─" * (w + 2) + "┐")
        out.append("│ " + content + " " * (w - len(content)) + " │")
        out.append("└" + "─" * (w + 2) + "┘")
    return out


def ui_tick(ok, fail, total, started, *, last="", in_flight=0, fails=None, force=False):
    """Non-TTY throttle: max 1 box per 5s (pitfall #29). Final always via print_status_box(final=True)."""
    global _last_ui
    try:
        tty = bool(sys.stdout.isatty())
    except Exception:
        tty = False
    if force or tty or (time.time() - _last_ui) > 5.0:
        _last_ui = time.time()
        print_status_box(ok, fail, total, started_ts=started, in_flight=in_flight,
                         last=last, fails=fails)


# ─── farm core (unchanged logic) ────────────────────────────────────────
def norm_proxy(line: str) -> str | None:
    line = line.strip()
    if not line or line.startswith("#"):
        return None
    if "://" in line:
        return line
    parts = line.split(":")
    if len(parts) == 4:  # host:port:user:pass
        h, p, u, pw = parts
        # geonode :9000 speaks HTTP CONNECT here — socks5 times out (tested Aug 8)
        scheme = "http" if p == "9000" else "socks5"
        return f"{scheme}://{u}:{pw}@{h}:{p}"
    if len(parts) == 2:
        return f"http://{line}"
    return line


def fresh_proxy(template: str | None) -> str | None:
    """Per-account proxy. '{}' in the user part = geonode SID slot → random SID
    per account (sticky within account, rotating across accounts, one endpoint)."""
    if not template:
        return None
    if "{}" in template:
        return template.replace("{}", f"q{random.randint(10000, 99999)}")
    return template


HTTP: aiohttp.ClientSession | None = None
# solver drag timing is main-thread fidelity-sensitive: max 3 concurrent solves
SOLVER_SEM = asyncio.Semaphore(int(os.getenv("SOLVER_CONC", "3")))


async def solve_captcha() -> dict:
    # SOLVER ALWAYS DIRECT: (1) geonode proxy breaks aliyun SDK load in the
    # solver browser, (2) tempmail/solver traffic never goes via proxy anyway.
    # Proxy is only used for qoder.com API calls (the rate-limited surface).
    body = {"type": "aliyun", "scene_id": SCENE_ID, "prefix": PREFIX,
            "region": REGION, "timeout_s": 90}
    async with SOLVER_SEM:
        if HTTP is not None:
            async with HTTP.post(SOLVER, json=body, timeout=aiohttp.ClientTimeout(total=120)) as r:
                d = await r.json(content_type=None)
        else:
            d = (await asyncio.to_thread(preq.post, SOLVER, json=body, timeout=120)).json()
    # solver returns token nested: {solved, token: {deviceToken, certifyId, ...}}
    # accept both flat (security_token) and nested (token.deviceToken) shapes
    st = d.get("security_token") or (d.get("token") or {}).get("deviceToken")
    if not (d.get("solved") and st):
        raise RuntimeError("captcha")
    if "security_token" not in d:
        d["security_token"] = st
    if "token" not in d or not isinstance(d.get("token"), dict):
        d["token"] = {}
    return d


def xparam(tok: dict, st: str) -> str:
    return base64.b64encode(json.dumps({
        "certifyId": tok["certifyId"], "sceneId": tok["sceneId"],
        "isSign": True, "securityToken": st,
    }, separators=(",", ":")).encode()).decode()


def extract_qoder_code(body: str) -> str | None:
    # Real OTP sits in the font-size:40px cell. 232323/464646 = hex color decoys.
    try:
        j = json.loads(body)
        if isinstance(j, str):
            body = j
    except Exception:
        pass
    body = htmllib.unescape(body)
    m = re.search(r"font-size:40px[^>]*>\s*(\d{6})\s*<", body)
    if m:
        return m.group(1)
    m = re.search(r"letter-spacing:\s*5px[^>]*>\s*(\d{6})\s*<", body)
    return m.group(1) if m else None


async def fetch_otp(mail: EmailNator, timeout: int = 240) -> str:
    deadline = time.time() + timeout
    seen: set[str] = set()
    while time.time() < deadline:
        try:
            r = await asyncio.to_thread(
                mail.s.post, mail.LIST, json={"email": mail.address},
                headers=mail._headers(), impersonate=mail.impersonate, timeout=30)
            for m in (r.json() or {}).get("messageData") or []:
                mid = str(m.get("messageID") or "")
                if not mid or mid in seen:
                    continue
                blob = (str(m.get("from", "")) + str(m.get("subject", ""))).lower()
                if "qoder" not in blob:
                    continue
                seen.add(mid)
                r2 = await asyncio.to_thread(
                    mail.s.post, mail.LIST,
                    json={"email": mail.address, "messageID": mid},
                    headers=mail._headers(), impersonate=mail.impersonate, timeout=30)
                code = extract_qoder_code(r2.text or "")
                if code:
                    return code
        except Exception:
            pass
        await asyncio.sleep(2.5)
    raise TimeoutError("otp-timeout")


async def farm_one(idx: int, proxy: str | None, email_mode: str = "emailnator") -> tuple[str | None, str | None]:
    """Returns (line, None) on success, (None, err_short) on failure."""
    try:
        # proxy dict shared: emailnator AND qoder both go via this account's proxy.
        # (CF blocks emailnator on this VPS IP; direct worked pre-Aug 8, may return.)
        pkw = {"http": proxy, "https": proxy} if proxy else None
        # kick off captcha solve #1 + email account creation CONCURRENTLY
        if email_mode == "gmail":
            from gmail_adapter import GmailQoderMail
            mail = GmailQoderMail(idx=idx, proxies=pkw)
        else:
            mail = EmailNator(proxies=pkw)
        captcha1 = asyncio.create_task(solve_captcha())
        try:
            if email_mode == "gmail":
                email = mail.create_account()
            else:
                email = await asyncio.to_thread(mail.create_account)
        except Exception as e:
            captcha1.cancel()
            return None, f"mail:{type(e).__name__}"[:13]
        pwd = "Lucky" + "".join(random.choices(string.ascii_letters, k=6)) + "1!"

        kw = {"impersonate": "chrome131"}
        if proxy:
            kw["proxies"] = pkw
        s = creq.Session(**kw)

        try:
            r1 = await captcha1
        except Exception as e:
            return None, f"{type(e).__name__}"[:13] if "captcha" not in str(e) else "captcha"
        h1 = dict(BASE_H); h1["X-Captcha-Verify-Param"] = xparam(r1["token"], r1["security_token"])
        resp = await asyncio.to_thread(
            s.post, f"{Q}/api/v1/verificationCodes",
            json={"channel": "email", "scene": "register", "email": email},
            headers=h1, timeout=30)
        if resp.status_code != 200:
            return None, f"vc-{resp.status_code}"

        # captcha #2 pre-warms WHILE OTP is in flight
        captcha2 = asyncio.create_task(solve_captcha())
        try:
            if email_mode == "gmail":
                code = await asyncio.to_thread(mail.fetch_otp)
            else:
                code = await fetch_otp(mail)
        except TimeoutError:
            captcha2.cancel()
            return None, "otp-timeout"
        try:
            r2 = await captcha2
        except Exception:
            return None, "captcha"
        h2 = dict(BASE_H); h2["X-Captcha-Verify-Param"] = xparam(r2["token"], r2["security_token"])
        name = email.split("@")[0].replace(".", " ")[:24]
        resp = await asyncio.to_thread(
            s.post, f"{Q}/api/v1/users",
            json={"type": "email_pwd", "email": email, "password": pwd,
                  "code": code, "name": name, "invitation_code": ""},
            headers=h2, timeout=30)
        if resp.status_code not in (200, 201):
            return None, f"reg-{resp.status_code}"

        # verify session is actually live — poll /api/v1/me up to 6s.
        # NOTE: session cookies live in s.cookies; BASE_H must NOT override them.
        authed = False
        for _ in range(6):
            me = await asyncio.to_thread(s.get, f"{Q}/api/v1/me", headers=BASE_H, timeout=30)
            if me.status_code == 200:
                authed = True
                break
            await asyncio.sleep(1)
        if not authed:
            return None, "no-session"

        resp = await asyncio.to_thread(
            s.post, f"{Q}/api/v1/me/personal-access-tokens",
            json={"name": "farm", "expires_at": PAT_EXP}, headers=BASE_H, timeout=30)
        if resp.status_code not in (200, 201):
            return None, f"pat-{resp.status_code}"
        token = (resp.json() or {}).get("token")
        if not token:
            return None, "pat-empty"

        # smoke-test the PAT: exchange → jt, then verify via Cosy quota endpoint
        try:
            xr = await asyncio.to_thread(
                preq.post, "https://openapi.qoder.sh/api/v1/jobToken/exchange",
                json={"personal_token": token}, timeout=15)
            jt = (xr.json() or {}).get("token", "")
            if not jt:
                return None, "pat-noexchange"
            # Cosy quota check — token jt-* lives on openapi.qoder.sh (Cosy API),
            # NOT api.qoder.com. Hit quota/usage with the Cosy signature headers.
            now_gmt = datetime.now(timezone.utc).strftime('%a, %d %b %Y %H:%M:%S GMT')
            sig = hashlib.md5(f"cosy&war, war never changes&{now_gmt}".encode()).hexdigest()
            ch = {
                "Authorization": f"Bearer {jt}",
                "Cosy-Version": "1.1.5",
                "Cosy-ClientType": "5",
                "Cosy-MachineOS": "x86_64_linux",
                "Cosy-MachineId": "00000000-0000-0000-0000-000000000000",
                "Cosy-MachineToken": "",
                "Cosy-MachineType": "",
                "Cosy-MachineCode": "",
                "appcode": "cosy",
                "login-version": "v2",
                "date": now_gmt,
                "signature": sig,
                "User-Agent": "Go-http-client/2.0",
                "Accept": "application/json",
                "Content-Type": "application/json",
            }
            # Cosy quota check: fresh jt-tokens need a few seconds to become
            # routable (401 then 200 observed ~5s after exchange). Retry 3x
            # with 2s spacing before declaring the PAT dead.
            mr = None
            for _qi in range(3):
                mr = await asyncio.to_thread(
                    preq.get, "https://openapi.qoder.sh/api/v2/quota/usage",
                    headers=ch, timeout=15)
                if mr.status_code != 401:
                    break
                await asyncio.sleep(2)
            if mr.status_code == 401:
                return None, "pat-dead"
            if mr.status_code != 200:
                return None, f"pat-{mr.status_code}"
        except Exception:
            return None, "pat-verify-err"

        line = f"{email}|{pwd}|{token}"
        async with LOCK:
            with LATEST.open("a") as f:
                f.write(token + "\n")
        return line, None
    except Exception as e:
        msg = str(e) or type(e).__name__
        msg = re.sub(r"\s+", " ", msg)[:13]
        return None, msg or type(e).__name__[:13]


LOCK = asyncio.Lock()


# ─── control + state ────────────────────────────────────────────────────
STATE_FILE = os.path.join(_DIR, ".state.json")
STOP_FILE = os.path.join(_DIR, ".stop")
CANCEL_FILE = os.path.join(_DIR, ".cancel")
RESUME_FILE = os.path.join(_DIR, ".resume")
RESTART_FILE = os.path.join(_DIR, ".restart")


def check_control():
    if os.path.exists(CANCEL_FILE):
        os.remove(CANCEL_FILE)
        return "cancel"
    if os.path.exists(STOP_FILE):
        os.remove(STOP_FILE)
        return "stop"
    return None


def load_state():
    try:
        with open(STATE_FILE) as f:
            return json.load(f)
    except Exception:
        return {}


def save_state(state):
    try:
        with open(STATE_FILE, "w") as f:
            json.dump(state, f, indent=2)
    except Exception:
        pass


def clear_state():
    for p in [STATE_FILE, STOP_FILE, CANCEL_FILE, RESUME_FILE, RESTART_FILE]:
        try:
            if os.path.exists(p):
                os.remove(p)
        except Exception:
            pass


# ─── mode presets (tinggal angka) ───────────────────────────────────────
MODES = {
    "normal": {"workers": 3, "sleep_between": 2, "sleep_fail": 1},
    # fast: workers 6, but SOLVER_CONC stays 3 — solver is the bottleneck
    "fast":   {"workers": 6, "sleep_between": 1, "sleep_fail": 1},
    "auto":   {"workers": 4, "sleep_between": 2, "sleep_fail": 1,
               "loop_batch": 10, "loop_pause": 60, "loop_max_fail": 12},
}


def _ensure_solver() -> bool:
    """Health-check local solver :8877. systemd-managed — warn, don't spawn."""
    try:
        d = preq.get(SOLVER_HEALTH, timeout=5).json()
        return bool(d.get("status") == "ok")
    except Exception:
        return False


async def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("-n", type=int, default=10, help="jumlah akun (target OK)")
    ap.add_argument("--mode", type=int, choices=[1, 2, 3], default=None,
                    help="1=normal w3, 2=fast w6, 3=auto loop w4")
    ap.add_argument("-w", "--workers", type=int, default=None, help="override workers")
    ap.add_argument("--proxies", default="", help="proxies.txt (rotate per account)")
    ap.add_argument("--loop-batch", type=int, default=None, help="mode 3: target per loop")
    ap.add_argument("--loop-delay", type=float, default=None, help="mode 3: jeda antar loop (menit)")
    ap.add_argument("--email-mode", choices=["emailnator", "gmail"], default="emailnator",
                    help="email source: emailnator (default) or gmail IMAP plus-address")
    args = ap.parse_args()

    print(BANNER, flush=True)

    if os.path.exists(RESTART_FILE):
        clear_state()

    mode = {1: "normal", 2: "fast", 3: "auto"}.get(args.mode or 1, "normal")
    mcfg = dict(MODES[mode])
    workers = args.workers or mcfg["workers"]
    if args.loop_batch is not None:
        mcfg["loop_batch"] = args.loop_batch
    if args.loop_delay is not None:
        mcfg["loop_pause"] = args.loop_delay * 60  # menit → detik

    proxies: list[str | None] = [None]
    if args.proxies:
        lines = [norm_proxy(l) for l in Path(args.proxies).read_text().splitlines()]
        proxies = [p for p in lines if p] or [None]

    # state / resume
    st = load_state()
    resumed = bool(os.path.exists(RESUME_FILE)) and st.get("attempt", 0) > 0
    if resumed:
        try:
            os.remove(RESUME_FILE)
        except Exception:
            pass
    ok = st.get("ok", 0) if resumed else 0
    fails = st.get("fail", 0) if resumed else 0
    attempt = st.get("attempt", 0) if resumed else 0
    fail_history = st.get("fails", []) if resumed else []
    results: list[str] = []

    # solver check (systemd-managed: warn, don't spawn)
    solver_ok = _ensure_solver()
    if not solver_ok:
        print("⚠ solver down: systemctl --user start captcha-solver", flush=True)

    lines = [
        "┌" + "─" * (BW + 2) + "┐",
        _row(f"START  target={args.n}  mode={mode}"),
        _row(f"workers={workers}  solver={'ok' if solver_ok else 'DOWN'}"),
        _row(f"proxy {len(proxies)} tmpl" if args.proxies else "proxy none (direct)"),
        _row(f"resume ok={ok} attempt={attempt}" if resumed else "fresh run"),
        _row(f"out {OUT}"),
        "└" + "─" * (BW + 2) + "┘",
    ]
    print("\n".join(lines), flush=True)

    sem = asyncio.Semaphore(workers)
    last = ""
    in_flight = 0
    stopped = None
    t0 = time.time()

    async def do_one(i: int):
        nonlocal ok, fails, attempt, last, in_flight, stopped
        async with sem:
            in_flight = min(in_flight + 1, workers)
            ctrl = check_control()
            if ctrl:
                stopped = ctrl
                last = f"{ctrl.upper()} by ctrl"
                in_flight = max(0, in_flight - 1)
                return
            attempt += 1
            tmpl = proxies[attempt % len(proxies)] if len(proxies) > 1 else proxies[0]
            proxy = fresh_proxy(tmpl)  # geonode SID rotation: fresh IP per account
            line, err = await farm_one(i + 1, proxy, email_mode=args.email_mode)
            in_flight = max(0, in_flight - 1)
            if line:
                ok += 1
                results.append(line)
                last = f"#{attempt} {line.split('@')[0][:14]}"
            else:
                fails += 1
                fail_history.append({"provider": "qoder", "err": err or "?", "ts": time.time()})
                last = f"#{attempt} {err or 'fail'}"
                await asyncio.sleep(mcfg["sleep_fail"])
            save_state({"ok": ok, "fail": fails, "attempt": attempt, "fails": fail_history})
            ui_tick(ok, fails, args.n, t0, last=last, in_flight=in_flight, fails=fail_history)

    async def run_batch(target: int, max_fail: int):
        nonlocal stopped, last
        while ok < target and fails < max_fail and not stopped:
            ctrl = check_control()
            if ctrl:
                stopped = ctrl
                last = f"{ctrl.upper()} by ctrl"
                break
            # launch up to `workers` new accounts; fails keep the loop going
            # until ok hits target or attempts budget (target + max_fail) runs out
            budget = target + max_fail - attempt
            n_launch = max(0, min(workers, budget))
            if n_launch <= 0:
                break
            await asyncio.gather(*[do_one(attempt + j) for j in range(n_launch)])
            if ok >= target or stopped:
                break
            await asyncio.sleep(mcfg["sleep_between"])

    global HTTP
    async with aiohttp.ClientSession() as HTTP:
        ui_tick(ok, fails, args.n, t0, last="start", force=True)
        if mode == "auto":
            loop_round = 0
            total_ok_all = 0
            while not stopped:
                loop_round += 1
                target = mcfg.get("loop_batch", 10)
                max_fail = mcfg.get("loop_max_fail", 12)
                ok = fails = 0
                fail_history = []
                t0 = time.time()
                print(f"\n{'─' * 46}", flush=True)
                print(f"  AUTO LOOP #{loop_round}  target={target}  total_ok={total_ok_all}", flush=True)
                print(f"{'─' * 46}\n", flush=True)
                while ok < target and fails < max_fail and not stopped:
                    ctrl = check_control()
                    if ctrl:
                        stopped = ctrl
                        last = f"{ctrl.upper()} by ctrl"
                        break
                    n_launch = min(workers, target - ok)
                    if n_launch <= 0:
                        break
                    await asyncio.gather(*[do_one(attempt + j) for j in range(n_launch)])
                    await asyncio.sleep(mcfg["sleep_between"])
                total_ok_all += ok
                if stopped:
                    break
                pause = int(mcfg.get("loop_pause", 60))
                for _ in range(pause):
                    if os.path.exists(STOP_FILE) or os.path.exists(CANCEL_FILE):
                        check_control()
                        stopped = "stop"
                        break
                    await asyncio.sleep(1)
        else:
            await run_batch(args.n, max(args.n * 3, 10))
    HTTP = None

    save_state({"ok": ok, "fail": fails, "attempt": attempt, "fails": fail_history})

    stamp = time.strftime("%Y%m%d_%H%M%S")
    batch_f = OUT / f"keys_{stamp}.txt"
    batch_f.write_text("\n".join(results) + ("\n" if results else ""))

    if stopped:
        print(f"\n{stopped.upper()} — state saved (touch .resume to continue)", flush=True)
    print_status_box(ok, fails, args.n, started_ts=t0, last=last, final=True, fails=fail_history)
    print(f"keys -> {batch_f}  (+{len(results)} new, latest: {LATEST})", flush=True)


if __name__ == "__main__":
    asyncio.run(main())
