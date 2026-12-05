from django.urls import path

from .api_views import EventDetailAPIView, EventListCreateAPIView, EventLocationAPIView

app_name = "event_management_api"

urlpatterns = [
    path("locations/search/", EventLocationAPIView.as_view(), name="location-search"),
    path("", EventListCreateAPIView.as_view(), name="list"),
    path("<int:pk>/", EventDetailAPIView.as_view(), name="detail"),
]