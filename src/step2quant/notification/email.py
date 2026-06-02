from __future__ import annotations

import contextlib
import smtplib
import ssl
from dataclasses import dataclass
from email.message import EmailMessage

from tenacity import retry, stop_after_attempt, wait_exponential


@dataclass
class EmailConfig:
    host: str
    port: int
    username: str
    password: str
    from_addr: str
    to_addr: str
    use_starttls: bool = True


class EmailSender:
    def __init__(self, config: EmailConfig, retries: int = 3, retry_wait: float = 2):
        self.cfg = config
        self.retries = retries
        self.retry_wait = retry_wait

    def send(self, *, subject: str, html: str, text: str) -> None:
        retryer = retry(
            stop=stop_after_attempt(self.retries),
            wait=wait_exponential(min=max(self.retry_wait, 0.01), max=30),
            reraise=True,
        )
        retryer(self._send_once)(subject=subject, html=html, text=text)

    def _send_once(self, *, subject: str, html: str, text: str) -> None:
        msg = EmailMessage()
        msg["Subject"] = subject
        msg["From"] = self.cfg.from_addr
        msg["To"] = self.cfg.to_addr
        msg["List-Unsubscribe"] = f"<mailto:{self.cfg.from_addr}?subject=unsub>"
        msg.set_content(text)
        msg.add_alternative(html, subtype="html")

        ctx = ssl.create_default_context()
        if self.cfg.port == 465:
            # SSL-on-connect (Tencent Enterprise / QQ / 163 typical)
            with smtplib.SMTP_SSL(self.cfg.host, self.cfg.port, timeout=30, context=ctx) as s:
                if self.cfg.username and self.cfg.password:
                    s.login(self.cfg.username, self.cfg.password)
                s.send_message(msg)
            return

        with smtplib.SMTP(self.cfg.host, self.cfg.port, timeout=30) as s:
            if self.cfg.use_starttls and self.cfg.port != 25:
                with contextlib.suppress(smtplib.SMTPNotSupportedError):
                    s.starttls(context=ctx)
            if self.cfg.username and self.cfg.password:
                s.login(self.cfg.username, self.cfg.password)
            s.send_message(msg)
