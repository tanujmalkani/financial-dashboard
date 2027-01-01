import unittest
from datetime import date, time
from decimal import Decimal

from bank_email_parser import ParseError
from bank_email_parser import parse_email as upstream

from financial_dashboard.services.alert_parser import parse_email

SHORT = (
    "Greetings from IDFC FIRST Bank. Your A/C XXXXXXX1234 has been debited by "
    "INR 70.00 on 01/01/2027 18:33. New balance is INR 1,23,456.78CR."
)


class CompactDebitTests(unittest.TestCase):
    def test_plain_and_html(self):
        for msg in (SHORT, SHORT.replace("70.00", "<b>70.00</b>").replace(" INR", "&nbsp;INR")):
            txn = parse_email("idfc", msg).transaction
            self.assertEqual(txn.direction, "debit")
            self.assertEqual(txn.account_mask, "XXXXXXX1234")
            self.assertEqual(txn.amount.amount, Decimal("70.00"))
            self.assertEqual(txn.balance.amount, Decimal("123456.78"))
            self.assertEqual(txn.transaction_date, date(2027, 1, 1))
            self.assertEqual(txn.transaction_time, time(18, 33))
            self.assertIsNone(txn.channel)
            self.assertIsNone(txn.reference_number)
            self.assertIsNone(txn.counterparty)

    def test_day_first(self):
        txn = parse_email("idfc", SHORT.replace("01/01", "04/02")).transaction
        self.assertEqual(txn.transaction_date, date(2027, 2, 4))

    def test_reject_invalid_or_ambiguous(self):
        for msg in (SHORT.replace("01/01", "31/02"), SHORT.replace("CR.", "DR."),
                    SHORT.replace("70.00", "7,0.00"), SHORT + " " + SHORT):
            with self.assertRaises(ParseError):
                parse_email("idfc", msg)

    def test_existing_transfer_alerts(self):
        for action, party in (("credited with", "received from"), ("debited by", "paid to")):
            msg = (f"Your A/C XXXXXXX1234 has been {action} INR 500.00 on "
                   f"15-01-2026 10:30:00 vide RTGS payment reference ABC123 {party} "
                   "Example. New balance is INR 1,000.00CR.")
            self.assertEqual(parse_email("idfc", msg), upstream("idfc", msg))
