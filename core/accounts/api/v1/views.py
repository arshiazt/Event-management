from rest_framework.generics import CreateAPIView
from datetime import timedelta
from .serializers import (RegistrationSerializer, VerifyOTPSerializer, PasswordResetVerifySerializer,
                          ResendOTPSerializer, LoginSerializer, PasswordResetRequestSerializer, PhoneChangeVerifySerializer,
                          PasswordResetConfirmSerializer, PasswordChangeSerializer, PhoneChangeRequestSerializer)
from rest_framework.response import Response
from rest_framework import status,  permissions
from django.utils import timezone
from django.db import transaction, IntegrityError
from rest_framework.views import APIView
from accounts.models import User, OTP
from accounts.tasks import send_otp
from drf_spectacular.utils import extend_schema
from rest_framework_simplejwt.views import TokenObtainPairView, TokenBlacklistView
from rest_framework_simplejwt.authentication import JWTAuthentication
from rest_framework.exceptions import ValidationError
from .throttles import *
from rest_framework_simplejwt.views import (TokenRefreshView, TokenVerifyView)

class RegistrationView(CreateAPIView):
    serializer_class = RegistrationSerializer
    throttle_classes = [RegisterThrottle]
    permission_classes = [permissions.AllowAny]

    def perform_create(self, serializer):
        try:
            with transaction.atomic():
                user = serializer.save()
                otp = OTP(
                    phone=user.phone,
                    purpose=OTP.Purpose.REGISTER
                )
                otp_code = otp.generate_otp()
                transaction.on_commit(
                    lambda: send_otp.delay(user.phone, otp_code)
                )
        except IntegrityError:
            raise ValidationError({
                'phone': 'This phone number is already registered.'
            })

class VerifyOTPView(APIView):
    throttle_classes = [VerifyOTPThrottle]
    permission_classes = [permissions.AllowAny]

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

            if not user or user.is_active:
                return Response(
                    {
                        'detail': 'Unable to verify account. Check your information.'
                    },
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
    
class ResendOTPView(APIView):
    throttle_classes = [ResendOTPThrottle]
    permission_classes = [permissions.AllowAny]

    @extend_schema(request=ResendOTPSerializer)
    def post(self, request):
        serializer = ResendOTPSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        phone = serializer.validated_data['phone']
        with transaction.atomic():
            user = User.objects.select_for_update().filter(
                phone=phone
            ).first()

            if not user or user.is_active:
                return Response(
                    {
                        'detail': 'Unable to resend OTP. Check your information.'
                    },
                    status=status.HTTP_400_BAD_REQUEST
                )
            
            OTP.objects.filter(
                phone=phone,
                purpose=OTP.Purpose.REGISTER,
                is_used=False
            ).update(is_used=True)

            otp = OTP(
                phone=phone,
                purpose=OTP.Purpose.REGISTER
            )
            otp_code = otp.generate_otp()

            transaction.on_commit(
                lambda: send_otp.delay(phone, otp_code)
            )

        return Response(
            {'detail': 'A new OTP has been sent.'},
            status=status.HTTP_200_OK
        )
    
class LoginApiView(TokenObtainPairView):
    serializer_class = LoginSerializer
    permission_classes = [permissions.AllowAny]
    throttle_classes = [LoginThrottle]

class CustomTokenRefreshView(TokenRefreshView):
    throttle_classes = [TokenRefreshThrottle]

class CustomTokenVerifyView(TokenVerifyView):
    throttle_classes = [TokenVerifyThrottle]

class LogoutView(TokenBlacklistView):
    authentication_classes = [JWTAuthentication]
    permission_classes = [permissions.IsAuthenticated]

class PasswordResetRequestView(APIView):
    permission_classes = [permissions.AllowAny]
    throttle_classes = [PasswordResetRequestThrottle]

    @extend_schema(request=PasswordResetRequestSerializer)
    def post(self, request):
        serializer = PasswordResetRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        phone = serializer.validated_data['phone']

        with transaction.atomic():
            user = User.objects.select_for_update().filter(
                phone=phone,
                is_active=True
            ).first()

            if user:
                OTP.objects.filter(
                    phone=phone,
                    purpose=OTP.Purpose.PASSWORD_RESET,
                    is_used=False
                ).update(is_used=True)

                otp = OTP.objects.create(
                    phone=phone,
                    purpose=OTP.Purpose.PASSWORD_RESET
                )
                otp_code = otp.generate_otp()

                transaction.on_commit(
                    lambda: send_otp.delay(phone, otp_code)
                )

        return Response(
            {
                'message': 'If an active account exists, a verification code has been sent.'
            },
            status=status.HTTP_200_OK
        )

class PasswordResetVerifyView(APIView):
    permission_classes = [permissions.AllowAny]
    throttle_classes = [PasswordResetVerifyThrottle]

    @extend_schema(request=PasswordResetVerifySerializer)
    def post(self, request):
        serializer = PasswordResetVerifySerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        phone = serializer.validated_data['phone']
        otp_code = serializer.validated_data['otp_code']

        with transaction.atomic():
            user = User.objects.filter(
                phone=phone,
                is_active=True
            ).first()

            if not user:
                raise ValidationError({
                    'phone': 'Invalid verification information.'
                })

            otp = OTP.objects.select_for_update().filter(
                phone=phone,
                otp_code=otp_code,
                purpose=OTP.Purpose.PASSWORD_RESET,
                is_used=False
            ).order_by('-created_at').first()

            if not otp:
                raise ValidationError({
                    'otp_code': 'Invalid verification code.'
                })

            if timezone.now() - otp.created_at > timedelta(minutes=2):
                raise ValidationError({
                    'otp_code': 'Verification code has expired.'
                })

        return Response(
            {'message': 'Verification code is valid.'},
            status=status.HTTP_200_OK
        )
    
class PasswordResetConfirmView(APIView):
    permission_classes = [permissions.AllowAny]
    throttle_classes = [PasswordResetConfirmThrottle]

    @extend_schema(request=PasswordResetConfirmSerializer)
    def post(self, request):
        serializer = PasswordResetConfirmSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        phone = serializer.validated_data['phone']
        otp_code = serializer.validated_data['otp_code']
        password = serializer.validated_data['password']

        with transaction.atomic():
            user = User.objects.select_for_update().filter(
                phone=phone,
                is_active=True
            ).first()

            if not user:
                raise ValidationError({
                    'phone': 'Invalid verification information.'
                })

            otp = OTP.objects.select_for_update().filter(
                phone=phone,
                otp_code=otp_code,
                purpose=OTP.Purpose.PASSWORD_RESET,
                is_used=False
            ).order_by('-created_at').first()

            if not otp:
                raise ValidationError({
                    'otp_code': 'Invalid verification code.'
                })

            if timezone.now() - otp.created_at > timedelta(minutes=2):
                raise ValidationError({
                    'otp_code': 'Verification code has expired.'
                })

            user.set_password(password)
            user.save(update_fields=['password'])

            otp.is_used = True
            otp.save(update_fields=['is_used'])

        return Response(
            {'message': 'Password changed successfully.'},
            status=status.HTTP_200_OK
        )
    
class PasswordChangeView(APIView):
    permission_classes = [permissions.IsAuthenticated]
    throttle_classes = [PasswordChangeThrottle]

    @extend_schema(request=PasswordChangeSerializer)
    def post(self, request):
        serializer = PasswordChangeSerializer(
            data=request.data,
            context={'request': request}
        )
        serializer.is_valid(raise_exception=True)

        user = request.user
        old_password = serializer.validated_data['old_password']
        new_password = serializer.validated_data['new_password']

        if not user.check_password(old_password):
            raise ValidationError({
                'old_password': 'Current password is incorrect.'
            })

        user.set_password(new_password)
        user.save(update_fields=['password'])

        return Response(
            {'message': 'Password changed successfully.'},
            status=status.HTTP_200_OK
        )
    
class PhoneChangeRequestView(APIView):
    permission_classes = [permissions.IsAuthenticated]
    throttle_classes = [PhoneChangeRequestThrottle]

    @extend_schema(request=PhoneChangeRequestSerializer)
    def post(self, request):
        serializer = PhoneChangeRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        new_phone = serializer.validated_data['new_phone']

        with transaction.atomic():
            user = User.objects.select_for_update().get(
                pk=request.user.pk
            )

            if user.phone == new_phone:
                raise ValidationError({
                    'new_phone': 'New phone number must be different.'
                })

            if User.objects.filter(phone=new_phone).exists():
                raise ValidationError({
                    'new_phone': 'This phone number is already registered.'
                })

            OTP.objects.filter(
                user=user,
                purpose=OTP.Purpose.CHANGE_PHONE,
                is_used=False
            ).update(is_used=True)

            otp = OTP.objects.create(
                user=user,
                phone=new_phone,
                purpose=OTP.Purpose.CHANGE_PHONE
            )

            otp_code = otp.generate_otp()

            transaction.on_commit(
                lambda: send_otp.delay(new_phone, otp_code)
            )

        return Response(
            {'message': 'Verification code sent successfully.'},
            status=status.HTTP_200_OK
        )
    
class PhoneChangeVerifyView(APIView):
    permission_classes = [permissions.IsAuthenticated]
    throttle_classes = [PhoneChangeVerifyThrottle]

    @extend_schema(request=PhoneChangeVerifySerializer)
    def post(self, request):
        serializer = PhoneChangeVerifySerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        new_phone = serializer.validated_data['new_phone']
        otp_code = serializer.validated_data['otp_code']

        try:
            with transaction.atomic():

                user = User.objects.select_for_update().get(
                    id=request.user.id
                )

                if user.phone == new_phone:
                    raise ValidationError({
                        'new_phone': 'This is already your phone number.'
                    })

                otp = OTP.objects.select_for_update().filter(
                    user=user,
                    phone=new_phone,
                    otp_code=otp_code,
                    purpose=OTP.Purpose.CHANGE_PHONE,
                    is_used=False
                ).order_by('-created_at').first()

                if not otp:
                    raise ValidationError({
                        'otp_code': 'Invalid verification code.'
                    })

                if timezone.now() - otp.created_at > timedelta(minutes=2):
                    raise ValidationError({
                        'otp_code': 'Verification code has expired.'
                    })

                if User.objects.filter(phone=new_phone).exists():
                    raise ValidationError({
                        'new_phone': 'This phone number is already registered.'
                    })

                user.phone = new_phone
                user.save(update_fields=['phone'])

                otp.is_used = True
                otp.save(update_fields=['is_used'])

        except IntegrityError:
            raise ValidationError({
                'new_phone': 'This phone number is already registered.'
            })

        return Response(
            {'message': 'Phone number changed successfully.'},
            status=status.HTTP_200_OK
        )