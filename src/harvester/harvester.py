"""
Module 2: PAT Harvester
Meminta pembuatan Personal Access Token (pt-*) via API resmi setelah autentikasi.
"""

import time
import json
import urllib.request

class PATHarvester:
    def __init__(self, base_url="https://qoder.com"):
        self.base_url = base_url

    def create_pat(self, session_cookie, token_name=None, expires_at=1817830799999):
        if not token_name:
            token_name = f"workflow-pat-{int(time.time())}"

        url = f"{self.base_url}/api/v1/me/personal-access-tokens"
        headers = {
            "Cookie": session_cookie,
            "Content-Type": "application/json",
            "User-Agent": "Mozilla/5.0 QoderWorkflow/1.0",
            "Accept": "application/json"
        }
        payload = {
            "name": token_name,
            "expires_at": expires_at
        }
        req = urllib.request.Request(url, data=json.dumps(payload).encode(), headers=headers, method="POST")
        try:
            with urllib.request.urlopen(req, timeout=20) as res:
                data = json.loads(res.read().decode())
                return {
                    "success": True,
                    "token": data.get("token"),
                    "token_id": data.get("token_id"),
                    "raw": data
                }
        except Exception as e:
            return {"success": False, "error": str(e)}
