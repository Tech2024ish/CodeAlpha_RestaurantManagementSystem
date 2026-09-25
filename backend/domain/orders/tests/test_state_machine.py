from django.test import SimpleTestCase

from domain.orders.models import Order
from domain.orders.state_machine import ORDER_TRANSITIONS, can_transition


class OrderStateMachineTests(SimpleTestCase):
    def test_expected_lifecycle_transitions_are_allowed(self):
        lifecycle = [
            Order.Status.PENDING,
            Order.Status.CONFIRMED,
            Order.Status.PREPARING,
            Order.Status.READY,
            Order.Status.SERVED,
            Order.Status.COMPLETED,
        ]
        for current, target in zip(lifecycle, lifecycle[1:], strict=False):
            with self.subTest(current=current, target=target):
                self.assertTrue(can_transition(current, target))

    def test_cancellation_only_allowed_before_served_and_terminal_states_are_closed(self):
        for status in (
            Order.Status.PENDING,
            Order.Status.CONFIRMED,
            Order.Status.PREPARING,
            Order.Status.READY,
        ):
            self.assertTrue(can_transition(status, Order.Status.CANCELLED))
        self.assertFalse(can_transition(Order.Status.SERVED, Order.Status.CANCELLED))
        for terminal in (Order.Status.COMPLETED, Order.Status.CANCELLED):
            with self.subTest(terminal=terminal):
                self.assertEqual(ORDER_TRANSITIONS[terminal], frozenset())
                self.assertFalse(can_transition(terminal, Order.Status.PENDING))

    def test_skipping_or_reversing_lifecycle_states_is_rejected(self):
        self.assertFalse(can_transition(Order.Status.PENDING, Order.Status.PREPARING))
        self.assertFalse(can_transition(Order.Status.READY, Order.Status.CONFIRMED))
