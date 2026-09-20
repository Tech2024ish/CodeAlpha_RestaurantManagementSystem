from django.urls import path

from .views import TableEndpoint

urlpatterns = [path("", TableEndpoint.as_view(), name="tables-root")]
