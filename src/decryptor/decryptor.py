"""
Module 3: CLI Session Decryptor
Menjalankan login terisolasi dan mendekripsi .auth/user menggunakan AES-CBC-128.
"""

import os
import json
import base64
import tempfile
import shutil
import subprocess
from Crypto.Cipher import AES
from Crypto.Util.Padding import unpad

class SessionDecryptor:
    def __init__(self, cli_path="~/.local/bin/qodercli"):
        self.cli_path = os.path.expanduser(cli_path)

    def extract_session(self, pat_token, timeout=60):
        temp_home = tempfile.mkdtemp(prefix="qw_auth_")
        env = os.environ.copy()
        env["HOME"] = temp_home
        env["QODER_PERSONAL_ACCESS_TOKEN"] = pat_token

        try:
            subprocess.run([self.cli_path, "--list-models"], capture_output=True, text=True, timeout=timeout, env=env)
            
            mid_file = os.path.join(temp_home, ".qoder/.auth/machine_id")
            user_file = os.path.join(temp_home, ".qoder/.auth/user")

            if not os.path.exists(mid_file) or not os.path.exists(user_file):
                return {"success": False, "error": "Auth files not generated"}

            mid = open(mid_file).read().strip()
            enc_data = base64.b64decode(open(user_file, "rb").read())
            
            cipher = AES.new(mid[:16].encode("utf-8"), AES.MODE_CBC, iv=mid[:16].encode("utf-8"))
            decrypted_info = json.loads(unpad(cipher.decrypt(enc_data), 16))
            
            return {
                "success": True,
                "access_token": decrypted_info.get("access_token"),
                "email": decrypted_info.get("email"),
                "machine_id": mid,
                "user_info": decrypted_info
            }
        except Exception as e:
            return {"success": False, "error": str(e)}
        finally:
            shutil.rmtree(temp_home, ignore_errors=True)
