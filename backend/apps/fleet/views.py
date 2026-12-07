from rest_framework import generics, permissions
from rest_framework.exceptions import PermissionDenied

from .models import Bus
from .serializers import BusSerializer


class OperatorBusListCreateView(generics.ListCreateAPIView):
    serializer_class = BusSerializer

    def get_queryset(self):
        if not self.request.user.is_authenticated or self.request.user.role != "operator":
            raise PermissionDenied("Operator access is required.")
        return Bus.objects.filter(operator=self.request.user)

    def perform_create(self, serializer):
        if not self.request.user.is_authenticated or self.request.user.role != "operator":
            raise PermissionDenied("Operator access is required.")
        serializer.save(operator=self.request.user)


class OperatorBusDetailView(generics.RetrieveUpdateDestroyAPIView):
    serializer_class = BusSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        if not self.request.user.is_authenticated or self.request.user.role != "operator":
            raise PermissionDenied("Operator access is required.")
        return Bus.objects.filter(operator=self.request.user)

    def perform_destroy(self, instance):
        if instance.journeys.exists():
            raise PermissionDenied("A bus with journey records cannot be deleted.")
        instance.delete()
