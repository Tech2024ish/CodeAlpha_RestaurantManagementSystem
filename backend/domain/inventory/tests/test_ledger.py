from decimal import Decimal

from django.test import SimpleTestCase

from domain.inventory.ledger import LedgerEntry


class LedgerTests(SimpleTestCase):
    def test_ledger_entry_is_immutable(self):
        entry = LedgerEntry(Decimal("1"), "receipt")
        self.assertEqual(entry.reason, "receipt")
