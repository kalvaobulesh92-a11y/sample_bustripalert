"""Authentication and profile views."""

from rest_framework import generics, permissions, status
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView
from rest_framework_simplejwt.tokens import RefreshToken
from rest_framework_simplejwt.views import TokenObtainPairView, TokenRefreshView

from apps.accounts.models import CustomerProfile, UserPreferences, UserRole
from apps.accounts.permissions import log_audit
from apps.accounts.serializers import (
    BusTripTokenObtainPairSerializer,
    CustomerRegisterSerializer,
    UserProfileSerializer,
    UserSummarySerializer,
)


class RegisterView(generics.CreateAPIView):
    """Public registration endpoint creating CUSTOMER accounts only."""

    permission_classes = [permissions.AllowAny]
    serializer_class = CustomerRegisterSerializer
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "auth"

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = serializer.save()
        refresh = RefreshToken.for_user(user)
        refresh["role"] = user.role
        refresh["full_name"] = user.full_name
        refresh["language"] = user.preferred_voice_language
        log_audit(user, "USER_REGISTERED", "User", user.id, {"role": user.role}, request)
        return Response(
            {
                "message": "Customer account registered successfully.",
                "access": str(refresh.access_token),
                "refresh": str(refresh),
                "user": UserSummarySerializer(user).data,
            },
            status=status.HTTP_201_CREATED,
        )


class LoginView(TokenObtainPairView):
    """JWT login returning access, refresh, and user summary."""

    permission_classes = [permissions.AllowAny]
    serializer_class = BusTripTokenObtainPairSerializer
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "auth"


class RefreshView(TokenRefreshView):
    """JWT token refresh endpoint."""

    permission_classes = [permissions.AllowAny]


class LogoutView(APIView):
    """Blacklist refresh token on logout."""

    permission_classes = [permissions.IsAuthenticated]

    def post(self, request):
        refresh_token = request.data.get("refresh")
        if refresh_token:
            try:
                token = RefreshToken(refresh_token)
                token.blacklist()
            except Exception:
                return Response({"detail": "Invalid or expired refresh token."}, status=status.HTTP_400_BAD_REQUEST)
        log_audit(request.user, "USER_LOGOUT", "User", request.user.id, {}, request)
        return Response({"message": "Logged out successfully."}, status=status.HTTP_200_OK)


class ProfileView(generics.RetrieveUpdateAPIView):
    """Retrieve or update the authenticated user's profile and preferences."""

    permission_classes = [permissions.IsAuthenticated]
    serializer_class = UserProfileSerializer

    def get_object(self):
        user = self.request.user
        if user.role == UserRole.CUSTOMER:
            CustomerProfile.objects.get_or_create(user=user)
        UserPreferences.objects.get_or_create(user=user)
        return user
