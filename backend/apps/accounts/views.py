from django.conf import settings
from rest_framework import generics, permissions, serializers, status
from rest_framework.exceptions import PermissionDenied
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.exceptions import TokenError
from rest_framework_simplejwt.settings import api_settings
from rest_framework_simplejwt.tokens import RefreshToken
from rest_framework_simplejwt.views import TokenObtainPairView, TokenRefreshView

from .serializers import LoginTokenSerializer, RegistrationSerializer, UserSerializer


class RegisterView(generics.CreateAPIView):
    serializer_class = RegistrationSerializer

    def get_permissions(self):
        if settings.PUBLIC_REGISTRATION_ENABLED:
            return [permissions.AllowAny()]
        return [permissions.AllowAny()]

    def create(self, request, *args, **kwargs):
        if not settings.PUBLIC_REGISTRATION_ENABLED:
            raise PermissionDenied("Public account registration is disabled.")
        return super().create(request, *args, **kwargs)


class LoginView(TokenObtainPairView):
    serializer_class = LoginTokenSerializer


class RefreshView(TokenRefreshView):
    permission_classes = [permissions.AllowAny]


class LogoutSerializer(serializers.Serializer):
    refresh = serializers.CharField()

    def validate_refresh(self, value):
        try:
            token = RefreshToken(value)
        except TokenError as error:
            raise serializers.ValidationError("Invalid or expired refresh token.") from error
        token_user_id = token.payload.get(api_settings.USER_ID_CLAIM)
        if str(token_user_id) != str(self.context["request"].user.pk):
            raise serializers.ValidationError("This refresh token does not belong to the authenticated user.")
        return token

    def save(self, **kwargs):
        self.validated_data["refresh"].blacklist()


class LogoutView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request):
        serializer = LogoutSerializer(data=request.data, context={"request": request})
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(status=status.HTTP_204_NO_CONTENT)


class MeView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        return Response(UserSerializer(request.user).data)

    def patch(self, request):
        serializer = UserSerializer(request.user, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data)
