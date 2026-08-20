"""
Module 4: COSY Activity & Claim Engine
Menyusun signature MD5 dinamis dan memproses eligibility serta claim kuota/event.
"""

import hashlib
import json
import urllib.request
import urllib.parse
from datetime import datetime, timezone

class CosyClaimEngine:
    def __init__(self, base_url="https://openapi.qoder.sh", appcode="cosy", secret="cosy&war, war never changes"):
        self.base_url = base_url
        self.appcode = appcode
        self.secret = secret

    def generate_signature(self):
        now_gmt = datetime.now(timezone.utc).strftime('%a, %d %b %Y %H:%M:%S GMT')
        raw_str = f"{self.secret}&{now_gmt}"
        sig = hashlib.md5(raw_str.encode("utf-8")).hexdigest()
        return now_gmt, sig

    def get_headers(self, session_token, machine_id, runtime_info=None):
        runtime_info = runtime_info or {}
        now_gmt, sig = self.generate_signature()
        
        return {
            "Authorization": f"Bearer {session_token}",
            "Cosy-Version": "1.1.5",
            "Cosy-ClientType": "5",
            "Cosy-MachineOS": "arm64_darwin",
            "Cosy-MachineId": machine_id,
            "Cosy-MachineToken": runtime_info.get("machineToken", ""),
            "Cosy-MachineType": runtime_info.get("machineType", ""),
            "Cosy-MachineCode": runtime_info.get("machineCode", ""),
            "appcode": self.appcode,
            "login-version": "v2",
            "date": now_gmt,
            "signature": sig,
            "User-Agent": "Go-http-client/2.0",
            "Accept": "application/json",
            "Content-Type": "application/json"
        }

    def check_eligibility(self, session_token, machine_id, runtime_info=None):
        url = f"{self.base_url}/api/v2/activity/claim/eligibility"
        headers = self.get_headers(session_token, machine_id, runtime_info)
        req = urllib.request.Request(url, headers=headers)
        try:
            with urllib.request.urlopen(req, timeout=20) as res:
                return json.loads(res.read().decode())
        except Exception as e:
            return {"code": -1, "error": str(e)}

    def claim_activity(self, activity_id, session_token, machine_id, runtime_info=None):
        encoded_id = urllib.parse.quote(activity_id, safe="")
        url = f"{self.base_url}/api/v2/activity/claim?activityId={encoded_id}"
        headers = self.get_headers(session_token, machine_id, runtime_info)
        req = urllib.request.Request(url, headers=headers, method="POST")
        try:
            with urllib.request.urlopen(req, timeout=20) as res:
                return json.loads(res.read().decode())
        except Exception as e:
            return {"code": -1, "error": str(e)}

    def get_quota_usage(self, session_token, machine_id):
        url = f"{self.base_url}/api/v2/quota/usage"
        headers = self.get_headers(session_token, machine_id)
        req = urllib.request.Request(url, headers=headers)
        try:
            with urllib.request.urlopen(req, timeout=20) as res:
                return json.loads(res.read().decode())
        except Exception as e:
            return {"code": -1, "error": str(e)}
