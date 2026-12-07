from django.urls import path

from .views import SupportTicketListCreateView

urlpatterns = [
    path("support/tickets/", SupportTicketListCreateView.as_view(), name="support-tickets"),
]
