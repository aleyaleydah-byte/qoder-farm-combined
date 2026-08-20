"""
Main CLI Orchestrator: Unified Qoder Pipeline
Menghubungkan 5 modul: Provisioning -> Harvester -> Decryptor -> Claimer -> Gateway
"""

import sys
import json
import argparse
from src.provisioner.provisioner import QoderProvisioner
from src.harvester.harvester import PATHarvester
from src.decryptor.decryptor import SessionDecryptor
from src.claimer.claim_engine import CosyClaimEngine

def main():
    parser = argparse.ArgumentParser(description="Qoder Workflow: Unified Suite & AI Gateway Engine")
    parser.add_argument("--action", choices=["verify-pat", "scan-eligibility", "info"], default="info", help="Action to execute")
    parser.add_argument("--pat", type=str, help="Qoder Personal Access Token (pt-*)")
    
    args = parser.parse_args()

    print("=" * 65)
    print(" ⚡ QODER WORKFLOW — UNIFIED SUITE & AI GATEWAY")
    print("=" * 65)

    if args.action == "info":
        print("[+] Modules Loaded:")
        print("    1. Provisioner  : Google Workspace & SSO Authentication")
        print("    2. Harvester    : Automated PAT Generation API")
        print("    3. Decryptor    : AES-CBC-128 CLI Session Decryption")
        print("    4. Claim Engine : Dynamic COSY Signature & Activity Claim")
        print("    5. AI Gateway   : Drop-in OpenAI REST API (/v1/chat/completions)")
        print("\n[+] Run 'npm start' to launch the local OpenAI API Gateway.")
        return

    if args.action in ["verify-pat", "scan-eligibility"]:
        if not args.pat:
            print("[!] Error: Parameter --pat wajib disertakan.")
            sys.exit(1)

        pat_str = str(args.pat)
        print(f"[*] Menjalankan verifikasi PAT: {pat_str[:15]}...")
        decryptor = SessionDecryptor()
        res = decryptor.extract_session(pat_str)

        if not res.get("success"):
            print(f"[!] Gagal mengekstrak sesi CLI: {res.get('error')}")
            return

        jt = res.get("access_token")
        mid = res.get("machine_id")
        print(f"[+] Sesi Berhasil Diekstrak: {str(jt)[:15]}... (Machine ID: {mid})")

        claimer = CosyClaimEngine()
        quota = claimer.get_quota_usage(jt, mid)
        print("\n[+] Kuota Akun Riil:")
        print(json.dumps(quota, indent=2))

        elig = claimer.check_eligibility(jt, mid)
        print("\n[+] Scan Eligibility Event & Bonus Calls:")
        print(json.dumps(elig, indent=2))

if __name__ == "__main__":
    main()
