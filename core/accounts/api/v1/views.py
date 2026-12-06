from rest_framework.generics import CreateAPIView
from .serializers import (RegistrationSerializer, VerifyOTPSerializer)
from django.utils import timezone
from django.db import transaction
from rest_framework.views import APIView
from accounts.models import User, OTP
from accounts.tasks import send_otp

class RegistrationView(CreateAPIView):
    serializer_class = RegistrationSerializer

    def perform_create(self, serializer):
        user = serializer.save()
        otp = OTP(
            phone=user.phone,
            purpose=OTP.Purpose.REGISTER
        )
        otp_code = otp.generate_otp()
        send_otp.delay(user.phone, otp_code)