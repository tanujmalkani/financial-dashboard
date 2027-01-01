"""Use the upstream parser first, then handle compact IDFC debit notices."""

import re
from datetime import datetime
from decimal import Decimal

from bank_email_parser import Money, ParsedEmail, ParseError, TransactionAlert
from bank_email_parser import parse_email as parse_upstream
from bs4 import BeautifulSoup

_INR = r"(?:[0-9]+|[0-9]{1,2}(?:,[0-9]{2})*,[0-9]{3}|[0-9]{1,3}(?:,[0-9]{3})+)\.[0-9]{2}"
_SHORT = re.compile(
    r"\bYour A/C (?P<account>X{3,}[0-9]{4}) has been debited by INR\s*"
    rf"(?P<amount>{_INR}) on (?P<stamp>[0-9]{{2}}/[0-9]{{2}}/[0-9]{{4}} [0-9]{{2}}:[0-9]{{2}})"
    rf"\s*\.\s*New balance is INR\s*(?P<balance>{_INR})\s*CR\b",
    re.IGNORECASE,
)


def parse_email(bank: str, html: str) -> ParsedEmail:
    try:
        return parse_upstream(bank, html)
    except ParseError:
        if bank.strip().lower() != "idfc" or len(html) > 500_000:
            raise
        text = " ".join(BeautifulSoup(html, "html.parser").stripped_strings)
        matches = _SHORT.findall(" ".join(text.split()))
        if len(matches) != 1:
            raise
        account, amount, stamp, balance = matches[0]
        try:
            when = datetime.strptime(stamp, "%d/%m/%Y %H:%M")
        except ValueError as exc:
            raise ParseError("Invalid IDFC debit timestamp") from exc
        return ParsedEmail(
            bank="idfc",
            email_type="idfc_account_alert",
            transaction=TransactionAlert(
                direction="debit",
                account_mask=account,
                amount=Money(amount=Decimal(amount.replace(",", ""))),
                balance=Money(amount=Decimal(balance.replace(",", ""))),
                transaction_date=when.date(),
                transaction_time=when.time(),
            ),
        )
