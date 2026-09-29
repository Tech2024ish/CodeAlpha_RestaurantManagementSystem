from django.urls import path

from .views import (
    FinancialSummaryView,
    OrderStatusBreakdownView,
    OutstandingPaymentsView,
    PaymentMethodBreakdownView,
)

urlpatterns = [
    path(
        "<int:restaurant_id>/reports/financial-summary/",
        FinancialSummaryView.as_view(),
        name="restaurant-report-financial-summary",
    ),
    path(
        "<int:restaurant_id>/reports/payment-methods/",
        PaymentMethodBreakdownView.as_view(),
        name="restaurant-report-payment-methods",
    ),
    path(
        "<int:restaurant_id>/reports/order-statuses/",
        OrderStatusBreakdownView.as_view(),
        name="restaurant-report-order-statuses",
    ),
    path(
        "<int:restaurant_id>/reports/outstanding-payments/",
        OutstandingPaymentsView.as_view(),
        name="restaurant-report-outstanding-payments",
    ),
]
