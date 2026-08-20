# Qoder Farm Combined — Unified Qoder Automation Suite

Gabungan dari 4 sumber + qoder-farm.zip ke satu pipeline kerja:

| Sumber | Fungsi | Status |
|--------|--------|--------|
| `qoder-farm` (lokal + zip) | Mass register (emailnator → captcha aliyun → OTP → session → PAT `pt-*`) | ✅ Jalan (1 akun/37s) |
| `okky-x0f/qoder-creator` | Login UI desktop (Playwright + stealth) — butuh Qoder Desktop app | ⚠️ Tidak relevan di VPS headless |
| `yogadwipayana/qoder_trial` | dual_claim: exchange PAT→jt, claim Ultimate 200, Pro Trial, Qwen3.8 800/2000 via machine-creds spoof | ✅ Jalan (pipeline qemu x86 di ARM) |
| `wuzzstoreservice/qoder-autoreg` | — | ❌ Repo 404 (private/deleted) |
| `d4ncboz/qoder-workflow` | Harvester PAT, Decryptor AES-CBC, Claim Engine COSY, OpenAI gateway :20240 | ✅ Gateway+claimer jalan |

## Komponen Terverifikasi (2026-08-20)

1. **Farm** → `scripts/qoder_farm_pat.py -n N -w W` — massa register, output `output/keys_*.txt` (email|pass|pt-...)
2. **Claim** → `scripts/dual_claim.py --pat pt-... --generate` — exchange + claim activity
   - **ARM fix**: `_run_runtime_info` otomatis pakai `qemu-x86_64 -L /tmp/qemu-l` + `LD_PRELOAD hooks/spoof_hw.so` (butuh /tmp/qemu-l: libc6, libstdc++, libgcc_s x86_64 dari .deb)
3. **Inject** → `scripts/inject_9router.py` — POST `http://127.0.0.1:20128/api/providers` (provider=qoder, apiKey=pt-, priority, isActive)
4. **Chat** → `curl 9router /v1/chat/completions` model `qoder/auto`
5. **Gateway lokal** → `src/gateway/server.js` port 20240 (d4ncboz)

## STATUS 2026-08-20 — Paywall Aktif

- Semua 76 PAT lama (Aug 8-19) + 1 akun baru Aug 20: **quota 0, `PLAN_TIER_FREE`, 403 code 112 (pricingUrl)**
- Activity claim `ultimate_200_free_invoke` → **"Activity not found"** (expired)
- `qwen38_800_invoke` / `qwen38_2000_invoke` → `canClaim: false, USER_NOT_ELIGIBLE` (butuh order/renew/upgrade)
- Machine-creds spoof dual_claim berhasil bypass exchange, tapi **tidak ada free credits yang bisa di-claim**
- **Kesimpulan: farming Qoder tidak profitable sampai Qoder buka lagi free quota.** Pipeline siap, tinggal jalan saat policy berubah.

## Cara Pakai

```bash
# 1. Farm 1 akun
python3 scripts/qoder_farm_pat.py -n 1 -w 1

# 2. Verifikasi quota
cat output/keys_latest.txt | python3 scripts/verify_pat.py
# (atau verify_qoder_quota.py dari skill qoder-automation)

# 3. Claim (kalau eligibility muncul lagi)
QODER_IDENTITY_DIR=$PWD \
QODER_SPOOF_SO=$PWD/hooks/spoof_hw.so \
QODER_RUNTIME_INFO=$PWD/runtime-info-linux-x64 \
python3 scripts/dual_claim.py --pat pt-XXX --generate

# 4. Inject ke 9router
python3 scripts/inject_9router.py

# 5. Test chat
NINEROUTER_API_KEY=$(grep -oP 'NINEROUTER_API_KEY=\K.*' ~/.hermes/.env | head -1) \
curl -s http://127.0.0.1:20128/v1/chat/completions \
  -H "Content-Type: application/json" -H "Authorization: Bearer $NINEROUTER_API_KEY" \
  -d '{"model":"qoder/auto","messages":[{"role":"user","content":"hi"}],"stream":false}'
```

## Setup QEMU x86 (wajib di ARM VPS)

```bash
# /tmp/qemu-l harus berisi:
#   lib64/ld-linux-x86-64.so.2   (dari libc6 amd64 .deb)
#   lib/libc.so.6, libstdc++.so.6, libgcc_s.so.1, libm.so.6, dll
# Sumber .deb:
#   libc6_2.42-0ubuntu3_amd64.deb (glibc)
#   libstdc++6_12.3.0-1ubuntu1~22.04.3_amd64.deb (gcc-12)
#   libgcc-s1_12.3.0-1ubuntu1~22.04.3_amd64.deb (gcc-12)
```