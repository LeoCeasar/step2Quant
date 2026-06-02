from unittest.mock import MagicMock, patch

from step2quant.notification.email import EmailConfig, EmailSender


def _cfg():
    return EmailConfig(host="localhost", port=1025, username="u", password="p",
                       from_addr="bot@x", to_addr="me@x")


def test_send_message_calls_smtp():
    with patch("step2quant.notification.email.smtplib.SMTP") as smtp_cls:
        smtp = MagicMock()
        smtp_cls.return_value.__enter__.return_value = smtp
        EmailSender(_cfg()).send(subject="S", html="<p>h</p>", text="t")
        smtp.starttls.assert_called_once()
        smtp.login.assert_called_once_with("u", "p")
        smtp.send_message.assert_called_once()
        msg = smtp.send_message.call_args.args[0]
        assert msg["Subject"] == "S"
        assert msg["From"] == "bot@x"
        assert msg["To"] == "me@x"


def test_send_skips_login_when_no_credentials():
    cfg = _cfg()
    cfg.username = ""
    cfg.password = ""
    with patch("step2quant.notification.email.smtplib.SMTP") as smtp_cls:
        smtp = MagicMock()
        smtp_cls.return_value.__enter__.return_value = smtp
        EmailSender(cfg).send(subject="S", html="<p>h</p>", text="t")
        smtp.login.assert_not_called()


def test_send_port_465_uses_smtp_ssl():
    """Port 465 must use smtplib.SMTP_SSL, not SMTP+STARTTLS (Tencent Enterprise / QQ / 163)."""
    cfg = EmailConfig(host="smtp.exmail.qq.com", port=465, username="u@x", password="p",
                      from_addr="u@x", to_addr="me@x")
    with patch("step2quant.notification.email.smtplib.SMTP_SSL") as ssl_cls, \
         patch("step2quant.notification.email.smtplib.SMTP") as plain_cls:
        s = MagicMock()
        ssl_cls.return_value.__enter__.return_value = s
        EmailSender(cfg).send(subject="S", html="<p>h</p>", text="t")
        ssl_cls.assert_called_once()
        plain_cls.assert_not_called()             # must NOT use plain SMTP for 465
        s.starttls.assert_not_called()            # SSL-on-connect skips STARTTLS upgrade
        s.login.assert_called_once_with("u@x", "p")
        s.send_message.assert_called_once()


def test_send_port_587_uses_smtp_with_starttls():
    """Port 587 keeps the existing STARTTLS path."""
    cfg = EmailConfig(host="smtp.gmail.com", port=587, username="u", password="p",
                      from_addr="u@x", to_addr="me@x")
    with patch("step2quant.notification.email.smtplib.SMTP") as plain_cls, \
         patch("step2quant.notification.email.smtplib.SMTP_SSL") as ssl_cls:
        s = MagicMock()
        plain_cls.return_value.__enter__.return_value = s
        EmailSender(cfg).send(subject="S", html="h", text="t")
        plain_cls.assert_called_once()
        ssl_cls.assert_not_called()
        s.starttls.assert_called_once()
        s.login.assert_called_once_with("u", "p")


def test_send_retries_on_smtp_error():
    import smtplib

    calls = {"n": 0}

    def fail_then_ok(*a, **kw):
        calls["n"] += 1
        if calls["n"] < 2:
            raise smtplib.SMTPException("temp")

    cfg = _cfg()
    with patch("step2quant.notification.email.smtplib.SMTP") as smtp_cls:
        smtp = MagicMock()
        smtp.send_message.side_effect = fail_then_ok
        smtp_cls.return_value.__enter__.return_value = smtp
        EmailSender(cfg, retries=3, retry_wait=0).send(subject="S", html="h", text="t")
    assert calls["n"] == 2
