from django.test import SimpleTestCase

from domain.orders.state_machine import can_transition


class OrderStateMachineTests(SimpleTestCase):
    def test_known_transition_is_allowed(self):
        self.assertTrue(can_transition("draft", "submitted"))
