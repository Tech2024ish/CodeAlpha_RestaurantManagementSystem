from django.urls import path

from .views import MenuEndpoint

urlpatterns = [path("", MenuEndpoint.as_view(), name="menu-root")]
