"""Internal Demo Control Dashboard API views (DEMO role only)."""

from django.shortcuts import get_object_or_404
from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.models import User, UserRole
from apps.accounts.permissions import IsDemoRole
from apps.internal_demo.models import DemoSession
from apps.internal_demo.services import (
    configure_demo_session,
    control_demo_session,
    get_eligible_demo_journeys,
    serialize_demo_session,
)
from apps.journeys.serializers import JourneyDetailSerializer


class DemoSetupOptionsView(APIView):
    """Returns eligible private journeys and latest DemoSession for recovery."""

    permission_classes = [IsDemoRole]

    def get(self, request):
        eligible = list(get_eligible_demo_journeys())
        active_session = (
            DemoSession.objects.filter(demo_user=request.user)
            .exclude(status=DemoSession.Status.ENDED)
            .select_related("journey__bus", "boarding_stop__bus_stop", "destination_stop__bus_stop")
            .first()
        )
        if not active_session:
            active_session = (
                DemoSession.objects.filter(demo_user=request.user)
                .select_related("journey__bus", "boarding_stop__bus_stop", "destination_stop__bus_stop")
                .first()
            )

        # Designated demo customers listed only as anonymized labels without PII leak
        demo_customers = [
            {
                "id": u.id,
                "label": f"Demo Customer #{idx + 1} (Lang: {u.preferred_voice_language.upper()})",
            }
            for idx, u in enumerate(User.objects.filter(role=UserRole.CUSTOMER, is_active=True).order_by("id")[:10])
        ]

        return Response(
            {
                "eligible_journeys": JourneyDetailSerializer(eligible, many=True).data,
                "designated_customers": demo_customers,
                "active_session": serialize_demo_session(active_session) if active_session else None,
                "setup_instructions": (
                    []
                    if eligible
                    else [
                        "1. Ensure an Operator account is VERIFIED by Admin.",
                        "2. Ensure the Operator has an active, Admin-VERIFIED private Bus.",
                        "3. Ensure the Operator has created an ELIGIBLE Journey on an approved Route.",
                    ]
                ),
            }
        )


class DemoSessionCreateView(APIView):
    permission_classes = [IsDemoRole]

    def post(self, request):
        journey_id = request.data.get("journey_id")
        if not journey_id:
            return Response({"journey_id": "journey_id is required."}, status=status.HTTP_400_BAD_REQUEST)
        session = configure_demo_session(
            demo_user=request.user,
            journey_id=int(journey_id),
            boarding_stop_id=int(request.data["boarding_stop_id"]) if request.data.get("boarding_stop_id") else None,
            destination_stop_id=int(request.data["destination_stop_id"]) if request.data.get("destination_stop_id") else None,
            designated_customer_id=int(request.data["designated_customer_id"]) if request.data.get("designated_customer_id") else None,
            create_demo_booking=bool(request.data.get("create_demo_booking", True)),
        )
        return Response(serialize_demo_session(session), status=status.HTTP_201_CREATED)


class DemoSessionDetailView(APIView):
    permission_classes = [IsDemoRole]

    def get(self, request, pk):
        session = get_object_or_404(DemoSession, pk=pk, demo_user=request.user)
        return Response(serialize_demo_session(session))


class DemoSessionControlView(APIView):
    permission_classes = [IsDemoRole]

    def post(self, request, pk):
        session = get_object_or_404(DemoSession, pk=pk, demo_user=request.user)
        action = request.data.get("action", "")
        speed = request.data.get("speed_multiplier")
        updated = control_demo_session(session, action=action, speed_multiplier=speed)
        return Response(serialize_demo_session(updated))
