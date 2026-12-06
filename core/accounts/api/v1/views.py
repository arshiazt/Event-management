from rest_framework.generics import CreateAPIView
from datetime import timedelta
from .serializers import (RegistrationSerializer, VerifyOTPSerializer)
from rest_framework.response import Response
from rest_framework import status
from django.utils import timezone
from django.db import transaction
from rest_framework.views import APIView
from accounts.models import User, OTP
from accounts.tasks import send_otp
from drf_spectacular.utils import extend_schema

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

class VerifyOTPView(APIView):

    @extend_schema(request=VerifyOTPSerializer)
    def post(self, request):
        serializer = VerifyOTPSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        phone = serializer.validated_data['phone']
        otp_code = serializer.validated_data['otp_code']

        with transaction.atomic():

            user = User.objects.select_for_update().filter(
                phone=phone
            ).first()

            if not user:
                return Response(
                    {'detail': 'User not found.'},
                    status=status.HTTP_404_NOT_FOUND
                )

            if user.is_active:
                return Response(
                    {'detail': 'User is already active.'},
                    status=status.HTTP_400_BAD_REQUEST
                )

            otp = OTP.objects.select_for_update().filter(
                phone=phone,
                otp_code=otp_code,
                purpose=OTP.Purpose.REGISTER,
                is_used=False
            ).order_by('-created_at').first()

            if not otp:
                return Response(
                    {'detail': 'Invalid OTP.'},
                    status=status.HTTP_400_BAD_REQUEST
                )

            expiration_time = otp.created_at + timedelta(minutes=2)

            if timezone.now() > expiration_time:
                return Response(
                    {'detail': 'OTP has expired.'},
                    status=status.HTTP_400_BAD_REQUEST
                )

            user.is_active = True
            user.save(update_fields=['is_active'])

            otp.is_used = True
            otp.save(update_fields=['is_used'])

        return Response(
            {'detail': 'Account activated successfully.'},
            status=status.HTTP_200_OK
        )