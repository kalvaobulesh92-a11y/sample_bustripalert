from rest_framework import generics, permissions
from rest_framework.exceptions import PermissionDenied

from .models import GPSUpdate
from .serializers import GPSUpdateSerializer
from apps.protection.services import process_gps_update


class GPSUpdateCreateView(generics.CreateAPIView):
    serializer_class = GPSUpdateSerializer
    permission_classes = [permissions.IsAuthenticated]

    def perform_create(self, serializer):
        if self.request.user.role != "operator":
            raise PermissionDenied("Operator access is required.")
        event_id = serializer.validated_data["event_id"]
        validated = serializer.validated_data
        update, created = GPSUpdate.objects.get_or_create(event_id=event_id, defaults=validated)
        if not created and (
            update.journey_id != validated["journey"].id
            or update.latitude != validated["latitude"]
            or update.longitude != validated["longitude"]
            or update.recorded_at != validated["recorded_at"]
        ):
            from rest_framework.exceptions import ValidationError
            raise ValidationError({"event_id": "This event identifier has already been used."})
        self._already_received = not created
        self._record = update
        process_gps_update(update)

    def create(self, request, *args, **kwargs):
        from rest_framework.response import Response
        from rest_framework import status

        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        self.perform_create(serializer)
        result = GPSUpdateSerializer(self._record).data
        return Response(result, status=status.HTTP_200_OK if self._already_received else status.HTTP_201_CREATED)


class OperatorGPSUpdateListView(generics.ListAPIView):
    serializer_class = GPSUpdateSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        user = self.request.user
        if user.role != "operator":
            raise PermissionDenied("Operator access is required.")

        queryset = GPSUpdate.objects.filter(
            journey__bus__operator=user,
        ).select_related("journey", "journey__bus", "journey__route")

        journey_id = self.request.query_params.get("journey")
        if journey_id:
            try:
                journey_id = int(journey_id)
            except (TypeError, ValueError):
                from rest_framework.exceptions import ValidationError
                raise ValidationError({"journey": "Journey must be an integer identifier."})
            queryset = queryset.filter(journey_id=journey_id)
        return queryset
