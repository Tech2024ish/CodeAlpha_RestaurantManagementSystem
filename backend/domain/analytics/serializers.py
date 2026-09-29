from rest_framework import serializers

from domain.orders.models import Order
from domain.payments.models import Payment


class ReportDateRangeSerializer(serializers.Serializer):
    start_date = serializers.DateField(input_formats=["%Y-%m-%d"])
    end_date = serializers.DateField(input_formats=["%Y-%m-%d"])

    def validate(self, attrs):
        if attrs["start_date"] > attrs["end_date"]:
            raise serializers.ValidationError(
                {"end_date": "End date must be on or after start date."}
            )
        return attrs


class FinancialSummarySerializer(serializers.Serializer):
    total_order_value = serializers.DecimalField(max_digits=28, decimal_places=2)
    total_amount_paid = serializers.DecimalField(max_digits=28, decimal_places=2)
    total_outstanding = serializers.DecimalField(max_digits=28, decimal_places=2)
    order_count = serializers.IntegerField()
    paid_order_count = serializers.IntegerField()
    partially_paid_order_count = serializers.IntegerField()
    unpaid_order_count = serializers.IntegerField()


class PaymentMethodBreakdownSerializer(serializers.Serializer):
    payment_method = serializers.ChoiceField(choices=Payment.Method.choices)
    total_amount_paid = serializers.DecimalField(max_digits=28, decimal_places=2)
    transaction_count = serializers.IntegerField()


class OrderStatusBreakdownSerializer(serializers.Serializer):
    status = serializers.ChoiceField(choices=Order.Status.choices)
    order_count = serializers.IntegerField()
    total_order_value = serializers.DecimalField(max_digits=28, decimal_places=2)


class OutstandingOrderSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    status = serializers.ChoiceField(choices=Order.Status.choices)
    created_at = serializers.DateTimeField()
    customer_id = serializers.IntegerField(allow_null=True)
    table_id = serializers.IntegerField(allow_null=True)
    order_total = serializers.DecimalField(source="total", max_digits=14, decimal_places=2)
    paid_total = serializers.DecimalField(max_digits=28, decimal_places=2)
    outstanding_total = serializers.DecimalField(max_digits=28, decimal_places=2)
    payment_status = serializers.CharField()
