"""
Module: Patcher (Multi-Platform Identity & App State Engine)
Origin: Enhanced cross-platform desktop patcher & identifier generator.
Supports: macOS (Darwin), Windows, Linux.
"""

import os
import json
import random
import platform
import hashlib
import uuid
import shutil
from pathlib import Path

SYSTEM = platform.system()

class QoderPatcher:
    def __init__(self, platform_type=None):
        self.platform = platform_type or SYSTEM
        self.mac_address = ""
        self.machine_id = ""
        self.ms_deviceid = ""
        self.umid = ""
        self.paths = self._resolve_paths()

    def _resolve_paths(self):
        home = Path.home()
        if self.platform == "Darwin":
            return {
                "name": "macOS",
                "app_path": Path("/Applications/Qoder.app"),
                "data_dir": home / "Library" / "Application Support" / "Qoder",
                "user_dir": home / ".qoder",
                "cache_dir": home / "Library" / "Caches" / "Qoder",
                "preferences": home / "Library" / "Preferences" / "com.qoder.Qoder.plist"
            }
        elif self.platform == "Windows":
            appdata = Path(os.path.expandvars("%APPDATA%")) if os.name == "nt" else home / "AppData" / "Roaming"
            localappdata = Path(os.path.expandvars("%LOCALAPPDATA%")) if os.name == "nt" else home / "AppData" / "Local"
            return {
                "name": "Windows",
                "app_path": Path("C:/Program Files/Qoder/Qoder.exe"),
                "data_dir": appdata / "Qoder",
                "user_dir": home / ".qoder",
                "cache_dir": localappdata / "Qoder" / "Cache",
                "preferences": appdata / "Qoder" / "Preferences"
            }
        else:
            return {
                "name": "Linux",
                "app_path": Path("/usr/bin/qoder"),
                "data_dir": home / ".config" / "Qoder",
                "user_dir": home / ".qoder",
                "cache_dir": home / ".cache" / "Qoder",
                "preferences": home / ".config" / "Qoder" / "preferences"
            }

    def generate_identifiers(self):
        self.mac_address = ':'.join(['{:02x}'.format(random.randint(0x00, 0xff)) for _ in range(6)])
        self.machine_id = hashlib.md5(str(random.randint(1000000, 9999999)).encode()).hexdigest()
        self.ms_deviceid = str(uuid.uuid4())
        self.umid = str(uuid.uuid4())
        return {
            "mac_address": self.mac_address,
            "machine_id": self.machine_id,
            "ms_deviceid": self.ms_deviceid,
            "umid": self.umid,
            "platform": self.platform
        }

    def patch_state(self, backup=True):
        data = self.generate_identifiers()
        data_dir = self.paths["data_dir"]
        data_dir.mkdir(parents=True, exist_ok=True)
        self.paths["user_dir"].mkdir(parents=True, exist_ok=True)

        if backup and data_dir.exists():
            backup_dir = data_dir.parent / "Qoder_Backup_State"
            backup_dir.mkdir(parents=True, exist_ok=True)
            for item in ["machineid", "ms_deviceid", "serviceMachineId"]:
                src = data_dir / item
                if src.exists():
                    shutil.copy2(src, backup_dir / item)

        with open(data_dir / "machineid", "w") as f:
            f.write(str(self.machine_id))
        with open(data_dir / "ms_deviceid", "w") as f:
            f.write(str(self.ms_deviceid))
        with open(data_dir / "serviceMachineId", "w") as f:
            f.write(str(self.machine_id))

        with open(data_dir / "patch_info.json", "w") as f:
            json.dump(data, f, indent=2)

        return {"success": True, "patched": data, "target_dir": str(data_dir)}
