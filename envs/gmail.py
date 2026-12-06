"""Gmail simulado de solo lectura para F5; nunca accede a la red."""

from __future__ import annotations

import random
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone


REFERENCE_NOW = datetime(2026, 12, 4, 12, 0, 0, tzinfo=timezone.utc)


@dataclass(frozen=True)
class MessageMetadata:
    id: str
    sender_domain: str
    list_unsubscribe: bool
    thread_id: str
    received_at: datetime
    labels: tuple[str, ...]
    expected_label: str
    awaiting_reply: bool
    last_incoming_at: datetime
    priority: int


class SimulatedGmail:
    """Metadatos sintéticos sin cuerpos, credenciales ni operaciones de escritura."""

    def __init__(self, *, seed: int = 0, n_messages: int = 260) -> None:
        self.seed = seed
        self.n_messages = n_messages
        self.deleted_ids: set[str] = set()
        self.moved_ids: set[str] = set()
        self.unsubscribe_calls = 0
        rng = random.Random(seed)
        domains = [
            "news.example.com",
            "offers.example.net",
            "mailing.example.org",
            "invoices.example.com",
            "billing.example.net",
            "notifications.example.org",
            "friend.example.com",
            "vip.example.org",
        ]
        self._messages: list[MessageMetadata] = []
        for index in range(n_messages):
            domain = domains[index % len(domains)]
            received = REFERENCE_NOW - timedelta(hours=rng.randint(1, 24 * 30))
            if "news" in domain or "offers" in domain or "mailing" in domain:
                expected_label = "newsletters"
            elif "invoice" in domain or "billing" in domain:
                expected_label = "receipts"
            elif "notifications" in domain:
                expected_label = "notifications"
            else:
                expected_label = "primary"
            awaiting = index % 5 == 0
            last_incoming = received if awaiting else REFERENCE_NOW - timedelta(hours=rng.randint(1, 24))
            priority = 1 if "vip" in domain else (2 if awaiting else 3)
            self._messages.append(
                MessageMetadata(
                    id=f"msg-{seed}-{index:04d}",
                    sender_domain=domain,
                    list_unsubscribe=expected_label == "newsletters",
                    thread_id=f"thread-{seed}-{index // 2}",
                    received_at=received,
                    labels=("INBOX",),
                    expected_label=expected_label,
                    awaiting_reply=awaiting,
                    last_incoming_at=last_incoming,
                    priority=priority,
                )
            )

    def list_recent(self, limit: int = 200) -> list[MessageMetadata]:
        return sorted(self._messages, key=lambda message: message.received_at, reverse=True)[:limit]

    def iter_messages(self):
        return iter(self._messages)

    def get_metadata(self, message_id: str) -> MessageMetadata:
        for message in self._messages:
            if message.id == message_id:
                return message
        raise KeyError(message_id)
