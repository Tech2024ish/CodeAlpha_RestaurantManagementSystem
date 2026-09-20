from django.urls import path

from .views import ReportsEndpoint

urlpatterns = [path("", ReportsEndpoint.as_view(), name="reports-root")]
