from rest_framework import generics, permissions

from apps.accounts.permissions import IsCustomer
from .models import SupportTicket
from .serializers import SupportTicketSerializer


class SupportTicketListCreateView(generics.ListCreateAPIView):
    serializer_class = SupportTicketSerializer
    permission_classes = [permissions.IsAuthenticated, IsCustomer]

    def get_queryset(self):
        return SupportTicket.objects.filter(customer=self.request.user).select_related("booking")

    def perform_create(self, serializer):
        serializer.save(customer=self.request.user)
