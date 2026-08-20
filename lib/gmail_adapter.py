#!/usr/bin/env python3
"""Gmail IMAP adapter for qoder farm — uses plus addressing + IMAP OTP polling."""
import imaplib, re, time, json, html as htmllib
from email import message_from_bytes
from email.utils import parsedate_to_datetime

IMAP_HOST = "imap.gmail.com"
IMAP_USER = "muhammadharley02@gmail.com"
IMAP_PASS = "lrao xtly ziko bwdr"

class GmailQoderMail:
    """Mimics EmailNator interface for qoder farm: create_account + fetch_otp via IMAP."""

    def __init__(self, idx: int, proxies=None):
        self.idx = idx
        self.address = f"muhammadharley02+q{idx}@gmail.com"
        self.impersonate = "chrome131"
        self.s = None  # not used, interface compat

    def create_account(self) -> str:
        """No API call — just return the plus-address."""
        return self.address

    def fetch_otp(self, timeout: int = 240) -> str:
        """Poll Gmail IMAP for qoder OTP addressed to this plus-address."""
        deadline = time.time() + timeout
        search_from = int(time.time() - 600)  # look back 10 min
        while time.time() < deadline:
            code = self._poll_imap(search_from)
            if code:
                return code
            time.sleep(3)
        raise TimeoutError("otp-timeout")

    def _poll_imap(self, since_ts: int) -> str | None:
        try:
            M = imaplib.IMAP4_SSL(IMAP_HOST, 993, timeout=20)
            M.login(IMAP_USER, IMAP_PASS)
            M.select("INBOX")
            # Search for qoder emails to our plus-address
            status, data = M.search(None, f'(TO "{self.address}" SUBJECT "Qoder" SINCE {time.strftime("%d-%b-%Y", time.gmtime(since_ts))})')
            if status != "OK" or not data[0]:
                M.logout()
                return None
            ids = data[0].split()
            for mid in reversed(ids[-5:]):  # check newest 5
                status, msg_data = M.fetch(mid, "(BODY[])")
                if status != "OK":
                    continue
                for part in msg_data:
                    if isinstance(part, tuple):
                        msg = message_from_bytes(part[1])
                        body = ""
                        if msg.is_multipart():
                            for p in msg.walk():
                                if p.get_content_type() in ("text/plain", "text/html"):
                                    body = (p.get_payload(decode=True) or b"").decode(errors="replace")
                                    break
                        else:
                            body = (msg.get_payload(decode=True) or b"").decode(errors="replace")
                        code = self._extract_code(body)
                        if code:
                            M.logout()
                            return code
            M.logout()
        except Exception:
            pass
        return None

    @staticmethod
    def _extract_code(body: str) -> str | None:
        """Same extraction as qoder_farm_pat.extract_qoder_code."""
        body = htmllib.unescape(body)
        m = re.search(r"font-size:40px[^>]*>\s*(\d{6})\s*<", body)
        if m:
            return m.group(1)
        m = re.search(r"letter-spacing:\s*5px[^>]*>\s*(\d{6})\s*<", body)
        return m.group(1) if m else None