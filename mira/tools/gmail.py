"""Gmail tools. Email text is written by strangers, so it is always untrusted."""

import base64
import re
from email.header import Header
from email.mime.text import MIMEText
from html.parser import HTMLParser

from .. import config
from ..safety import wrap_untrusted
from .base import Tool

SCOPES = [
    "https://www.googleapis.com/auth/gmail.send",
    "https://www.googleapis.com/auth/gmail.readonly",
]

EMAIL_PATTERN = re.compile(r"^[^@\s,;<>]+@[^@\s,;<>]+\.[^@\s,;<>]+$")
MAX_EMAILS = 5

_client = None


def get_gmail_client():
    """Log in once, the first time a Gmail tool is used."""
    global _client

    if _client is None:
        from google.auth.transport.requests import Request
        from google.oauth2.credentials import Credentials
        from google_auth_oauthlib.flow import InstalledAppFlow
        from googleapiclient.discovery import build

        creds = None

        if config.TOKEN_FILE.exists():
            creds = Credentials.from_authorized_user_file(
                str(config.TOKEN_FILE), SCOPES
            )

        if not creds or not creds.valid:
            if creds and creds.expired and creds.refresh_token:
                creds.refresh(Request())
            else:
                flow = InstalledAppFlow.from_client_secrets_file(
                    str(config.CLIENT_SECRET_FILE), SCOPES
                )
                creds = flow.run_local_server(port=0)

            config.TOKEN_FILE.write_text(creds.to_json())

        _client = build("gmail", "v1", credentials=creds)

    return _client


# ---------- reading ----------

def decode_base64url(data):
    padded = data + "=" * (-len(data) % 4)
    return base64.urlsafe_b64decode(padded).decode("utf-8", errors="replace")


class _TextExtractor(HTMLParser):
    """Collects the visible text of an HTML email."""

    def __init__(self):
        super().__init__()
        self.parts = []
        self._skip = 0

    def handle_starttag(self, tag, attrs):
        if tag in ("script", "style"):
            self._skip += 1

    def handle_endtag(self, tag):
        if tag in ("script", "style") and self._skip:
            self._skip -= 1

    def handle_data(self, data):
        if not self._skip and data.strip():
            self.parts.append(data.strip())


def strip_html(html):
    extractor = _TextExtractor()
    extractor.feed(html)
    return "\n".join(extractor.parts)


def _find_part(payload, mime_type):
    if payload.get("mimeType") == mime_type:
        data = payload.get("body", {}).get("data")
        if data:
            return decode_base64url(data)

    for part in payload.get("parts") or []:
        found = _find_part(part, mime_type)
        if found:
            return found

    return None


def extract_body(payload):
    """Pick the best readable text from a Gmail message payload."""
    plain = _find_part(payload, "text/plain")
    if plain:
        return plain.strip()

    html = _find_part(payload, "text/html")
    if html:
        return strip_html(html)

    data = payload.get("body", {}).get("data")
    if data:
        return decode_base64url(data).strip()

    return None


def _header(payload, name):
    for header in payload.get("headers", []):
        if header.get("name", "").lower() == name.lower():
            return header.get("value", "")
    return ""


def read_latest_email(count=1):
    try:
        count = max(1, min(int(count), MAX_EMAILS))
    except (TypeError, ValueError):
        count = 1

    service = get_gmail_client()

    listing = service.users().messages().list(
        userId="me", q="category:primary", maxResults=count
    ).execute()

    messages = listing.get("messages", [])

    if not messages:
        return "No messages found."

    blocks = []

    for item in messages[:count]:
        email = service.users().messages().get(userId="me", id=item["id"]).execute()
        payload = email.get("payload", {})
        body = extract_body(payload) or "(no readable text)"

        blocks.append(
            f"From: {_header(payload, 'From')}\n"
            f"Subject: {_header(payload, 'Subject')}\n"
            f"Date: {_header(payload, 'Date')}\n\n"
            f"{body}"
        )

    return wrap_untrusted("\n\n---\n\n".join(blocks), "EMAIL")


# ---------- sending ----------

def send_email(receiver, subject, body):
    receiver = str(receiver).strip()
    subject = str(subject)

    if not EMAIL_PATTERN.match(receiver):
        return "Error: that is not a valid single email address."

    if "\n" in subject or "\r" in subject:
        return "Error: the subject cannot contain line breaks."

    message = MIMEText(str(body), "plain", "utf-8")
    message["to"] = receiver
    # Plain English subjects stay plain; other scripts (Urdu, Hindi) are encoded.
    message["subject"] = subject if subject.isascii() else Header(subject, "utf-8")

    raw = base64.urlsafe_b64encode(message.as_bytes()).decode()

    get_gmail_client().users().messages().send(
        userId="me", body={"raw": raw}
    ).execute()

    return f"Email sent to {receiver}."


TOOLS = [
    Tool(
        name="read_latest_email",
        description="Read the latest primary Gmail message(s). Optional count, 1 to 5.",
        func=read_latest_email,
        parameters={
            "type": "object",
            "properties": {
                "count": {
                    "type": "integer",
                    "description": "How many recent emails to read (default 1).",
                }
            },
            "required": [],
        },
    ),
    Tool(
        name="send_email",
        description="Send an email when the user asks you to.",
        func=send_email,
        parameters={
            "type": "object",
            "properties": {
                "receiver": {"type": "string"},
                "subject": {"type": "string"},
                "body": {"type": "string"},
            },
            "required": ["receiver", "subject", "body"],
        },
        risky=True,
        describe=lambda receiver, subject, body: (
            f"SEND AN EMAIL\n  To: {receiver}\n  Subject: {subject}\n  Body: {body}"
        ),
    ),
]
