from django.urls import path

from .views import OrderPaymentSummaryView, OrderPaymentsView

urlpatterns = [
    path(
        "<int:restaurant_id>/orders/<int:order_id>/payments/",
        OrderPaymentsView.as_view(),
        name="order-payments",
    ),
    path(
        "<int:restaurant_id>/orders/<int:order_id>/payment-summary/",
        OrderPaymentSummaryView.as_view(),
        name="order-payment-summary",
    ),
]
