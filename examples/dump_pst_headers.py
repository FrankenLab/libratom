#!/usr/bin/env python3
"""Print envelope fields from every message in a PST file."""

import argparse
from email import policy
from email.parser import Parser
from email.utils import formataddr, getaddresses
from pathlib import Path
from typing import Dict, Iterable, List, Optional

from libratom.lib.pff import PffArchive

# MAPI property identifiers used in libpff recipient record sets.
_RECIPIENT_TYPE = 0x0C15
_EMAIL_ADDRESS_PROPERTIES = {0x3003, 0x39FE}
_SENDER_EMAIL_PROPERTIES = {0x0065, 0x0C1F}
_RECIPIENT_TYPE_NAMES = {1: "To", 2: "Cc", 3: "Bcc"}


def _entry_string(entry) -> Optional[str]:
    """Return a record-entry string, ignoring unsupported value types."""
    try:
        value = entry.get_data_as_string()
    except OSError:
        return None
    return value.strip() if value else None


def _message_property_string(message, property_ids: Iterable[int]) -> Optional[str]:
    """Find the first email-like string in the message record sets."""
    property_ids = set(property_ids)
    for record_set in message.record_sets:
        for entry in record_set.entries:
            if entry.get_entry_type() not in property_ids:
                continue
            value = _entry_string(entry)
            if value and "@" in value:
                return value
    return None


def _fallback_recipients(message) -> Dict[str, List[str]]:
    """Read recipient names and addresses from libpff recipient records."""
    recipients = message.recipients
    result = {"To": [], "Cc": [], "Bcc": []}
    if recipients is None:
        return result

    for index in range(recipients.number_of_recipients):
        record_set = recipients.get_recipient(index)
        recipient_type = 1
        addresses = []
        for entry in record_set.entries:
            entry_type = entry.get_entry_type()
            if entry_type == _RECIPIENT_TYPE:
                try:
                    recipient_type = entry.get_data_as_integer()
                except OSError:
                    pass
            elif entry_type in _EMAIL_ADDRESS_PROPERTIES:
                value = _entry_string(entry)
                if value and "@" in value:
                    addresses.append(value)

        field = _RECIPIENT_TYPE_NAMES.get(recipient_type, "To")
        for address in addresses:
            if address not in result[field]:
                result[field].append(address)

    return result


def _addresses_from_headers(headers, field: str) -> List[str]:
    """Extract bare email addresses from one RFC 5322 header field."""
    return [
        address for _, address in getaddresses(headers.get_all(field, [])) if address
    ]


def _format_sender(message, headers) -> str:
    """Return the header sender, or a libpff fallback when headers are absent."""
    sender = headers.get("From")
    if sender:
        return sender

    address = _message_property_string(message, _SENDER_EMAIL_PROPERTIES)
    return formataddr((message.sender_name or "", address or "")) or "<unknown>"


def dump_pst(path: Path, limit: Optional[int] = None) -> int:
    """Print message envelope fields and return the number of messages shown."""
    shown = 0
    with PffArchive(path) as archive:
        for message_number, message in enumerate(archive.messages(), start=1):
            if limit is not None and shown >= limit:
                break

            raw_headers = message.transport_headers or ""
            headers = Parser(policy=policy.default).parsestr(raw_headers)
            fallback = _fallback_recipients(message)

            to = headers.get("To") or ", ".join(fallback["To"])
            cc = headers.get("Cc") or ", ".join(fallback["Cc"])
            bcc = headers.get("Bcc") or ", ".join(fallback["Bcc"])
            date = headers.get("Date") or message.get_client_submit_time()
            subject = headers.get("Subject") or message.subject or "<no subject>"

            addresses = []
            for field in ("From", "To", "Cc", "Bcc"):
                addresses.extend(_addresses_from_headers(headers, field))
            if not addresses:
                addresses.extend(fallback["To"] + fallback["Cc"] + fallback["Bcc"])
                sender_address = _message_property_string(
                    message, _SENDER_EMAIL_PROPERTIES
                )
                if sender_address:
                    addresses.insert(0, sender_address)

            print(f"Message {message_number} (id={message.identifier})")
            print(f"  Date: {date}")
            print(f"  From: {_format_sender(message, headers)}")
            print(f"  To: {to or '<none>'}")
            if cc:
                print(f"  Cc: {cc}")
            if bcc:
                print(f"  Bcc: {bcc}")
            print(
                f"  Email addresses: {', '.join(dict.fromkeys(addresses)) or '<none>'}"
            )
            print(f"  Subject: {subject}")
            print()
            shown += 1

    return shown


def main() -> None:
    """Parse command-line arguments and dump the requested PST file."""
    parser = argparse.ArgumentParser(
        description="Dump sender, recipient, date, addresses, and subject from a PST file."
    )
    parser.add_argument("pst_file", type=Path, help="Path to the PST file")
    parser.add_argument(
        "--limit",
        type=int,
        default=None,
        help="Print at most this many messages (useful for a quick preview)",
    )
    args = parser.parse_args()

    if not args.pst_file.is_file():
        parser.error(f"PST file does not exist: {args.pst_file}")
    if args.limit is not None and args.limit < 1:
        parser.error("--limit must be at least 1")

    dump_pst(args.pst_file, args.limit)


if __name__ == "__main__":
    main()
