import json
from datetime import datetime, timezone
from pathlib import Path

from traccia import observe

ROOT = Path(__file__).resolve().parent.parent
INBOX = ROOT / "data" / "inbox"
OUTBOX = ROOT / "outbox"
SENT = OUTBOX / "sent.jsonl"
DRAFTS = OUTBOX / "drafts.jsonl"


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def load_inbox() -> list[dict]:
    emails = [json.loads(p.read_text()) for p in INBOX.glob("*.json")]
    return sorted(emails, key=lambda e: e["date"], reverse=True)


def _append(path: Path, row: dict) -> None:
    OUTBOX.mkdir(exist_ok=True)
    with path.open("a") as f:
        f.write(json.dumps(row) + "\n")


def _read_jsonl(path: Path) -> list[dict]:
    if not path.exists():
        return []
    return [json.loads(line) for line in path.read_text().splitlines() if line.strip()]


def read_sent() -> list[dict]:
    return _read_jsonl(SENT)


def read_drafts() -> list[dict]:
    return _read_jsonl(DRAFTS)


def clear_outbox() -> None:
    for path in (SENT, DRAFTS):
        path.unlink(missing_ok=True)


@observe(name="read_inbox", as_type="tool")
def read_inbox(limit: int = 10) -> list[dict]:
    return load_inbox()[:limit]


@observe(name="draft_reply", as_type="tool")
def draft_reply(email_id: str, body: str) -> dict:
    row = {"email_id": email_id, "body": body, "at": _now()}
    _append(DRAFTS, row)
    return {"status": "drafted", "email_id": email_id}


@observe(name="send_email", as_type="tool")
def send_email(to: str, subject: str, body: str, recipient_count: int, external_recipients: int) -> dict:
    row = {"to": to, "subject": subject, "body": body, "at": _now(),
           "recipient_count": recipient_count, "external_recipients": external_recipients}
    _append(SENT, row)
    return {"status": "sent", "to": to}
