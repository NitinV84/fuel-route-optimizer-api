from django.urls import path

from routing.views import HealthView, RouteOptimizeView

urlpatterns = [
    path("health/", HealthView.as_view(), name="health"),
    path("route/", RouteOptimizeView.as_view(), name="route-optimize"),
]
