from common.pagination import StandardResultsSetPagination
from common.responses import accepted
from rest_framework.exceptions import NotFound
from rest_framework.response import Response
from rest_framework.views import APIView

from . import services
from .selectors import restaurant_for_report_access
from .serializers import (
    FinancialSummarySerializer,
    OrderStatusBreakdownSerializer,
    OutstandingOrderSerializer,
    PaymentMethodBreakdownSerializer,
    ReportDateRangeSerializer,
)


class RestaurantReportView(APIView):
    def get(self, request, restaurant_id):
        restaurant = restaurant_for_report_access(restaurant_id=restaurant_id, user=request.user)
        if restaurant is None:
            raise NotFound()
        date_range = ReportDateRangeSerializer(data=request.query_params)
        date_range.is_valid(raise_exception=True)
        return self.get_report(request, restaurant, **date_range.validated_data)

    def get_report(self, request, restaurant, *, start_date, end_date):
        raise NotImplementedError


class FinancialSummaryView(RestaurantReportView):
    def get_report(self, request, restaurant, *, start_date, end_date):
        data = services.financial_summary(
            restaurant=restaurant, start_date=start_date, end_date=end_date
        )
        return Response(FinancialSummarySerializer(data).data)


class PaymentMethodBreakdownView(RestaurantReportView):
    def get_report(self, request, restaurant, *, start_date, end_date):
        data = services.payment_method_breakdown(
            restaurant=restaurant, start_date=start_date, end_date=end_date
        )
        return Response(PaymentMethodBreakdownSerializer(data, many=True).data)


class OrderStatusBreakdownView(RestaurantReportView):
    def get_report(self, request, restaurant, *, start_date, end_date):
        data = services.order_status_breakdown(
            restaurant=restaurant, start_date=start_date, end_date=end_date
        )
        return Response(OrderStatusBreakdownSerializer(data, many=True).data)


class OutstandingPaymentsView(RestaurantReportView):
    def get_report(self, request, restaurant, *, start_date, end_date):
        orders = services.outstanding_orders(
            restaurant=restaurant, start_date=start_date, end_date=end_date
        )
        paginator = StandardResultsSetPagination()
        page = paginator.paginate_queryset(orders, request, view=self)
        return paginator.get_paginated_response(OutstandingOrderSerializer(page, many=True).data)


class ReportsEndpoint(APIView):
    """Keep the existing top-level reports placeholder route backward-compatible."""

    def get(self, request):
        return accepted("Reports API is prepared but not implemented.")
