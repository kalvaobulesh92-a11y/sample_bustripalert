"""Journey search & detail URLs."""

from django.urls import path
from apps.bookings.views import JourneySeatLayoutView
from apps.journeys.views import JourneyDetailView, JourneyLocationChoicesView, JourneySearchView

urlpatterns = [
    path("locations/", JourneyLocationChoicesView.as_view(), name="journeys-locations"),
    path("search/", JourneySearchView.as_view(), name="journeys-search"),
    path("<int:pk>/", JourneyDetailView.as_view(), name="journeys-detail"),
    path("<int:pk>/seats/", JourneySeatLayoutView.as_view(), name="journeys-seats"),
]
