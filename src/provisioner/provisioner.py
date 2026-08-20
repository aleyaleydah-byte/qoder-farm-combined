"""
Module 1: Provisioner
Mengelola alur registrasi & login akun (Google SSO / Direct Email).
"""

import time
import json
import urllib.request
import urllib.parse

class QoderProvisioner:
    def __init__(self, base_url="https://qoder.com"):
        self.base_url = base_url

    def build_sso_url(self, callback_url="https://qoder.com/account/profile"):
        encoded_cb = urllib.parse.quote(callback_url, safe="")
        return f"{self.base_url}/sso/login/google?oauth_callback={encoded_cb}"

    def verify_account_status(self, session_cookie):
        url = f"{self.base_url}/api/v1/me/userplan"
        headers = {
            "Cookie": session_cookie,
            "User-Agent": "Mozilla/5.0 QoderWorkflow/1.0",
            "Accept": "application/json"
        }
        req = urllib.request.Request(url, headers=headers)
        try:
            with urllib.request.urlopen(req, timeout=15) as res:
                return json.loads(res.read().decode())
        except Exception as e:
            return {"error": str(e)}
