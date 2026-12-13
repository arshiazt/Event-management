
import pytest

from datetime import timedelta

from django.utils import timezone
from rest_framework import status
from rest_framework.test import APIRequestFactory, force_authenticate
from rest_framework_simplejwt.tokens import RefreshToken
from rest_framework_simplejwt.token_blacklist.models import BlacklistedToken

from accounts.models import User, OTP
from accounts.api.v1 import views


def create_user(phone="09123456789", active=True):
    user = User.objects.create_user(
        phone=phone,
        password="Strong!Pass987",
    )

    user.is_active = active
    user.save(update_fields=["is_active"])
    return user


def create_otp(
    phone,
    code="123456",
    purpose=OTP.Purpose.REGISTER,
    user=None,
    expired=False,
):
    otp = OTP.objects.create(
        user=user,
        phone=phone,
        otp_code=code,
        purpose=purpose,
    )

    if expired:
        OTP.objects.filter(pk=otp.pk).update(
            created_at=timezone.now() - timedelta(minutes=3)
        )
        otp.refresh_from_db()

    return otp


def call_view(monkeypatch, view_class, data=None, user=None):
    # Throttling در مرحله تست URLها بررسی می‌شود.
    monkeypatch.setattr(view_class, "throttle_classes", [])

    factory = APIRequestFactory()
    request = factory.post(
        "/",
        data or {},
        format="json",
    )

    if user is not None:
        force_authenticate(request, user=user)

    response = view_class.as_view()(request)
    return response


@pytest.mark.django_db
class TestRegistrationView:

    def test_successful_registration(self, monkeypatch):
        response = call_view(
            monkeypatch,
            views.RegistrationView,
            {
                "phone": "09123456789",
                "password": "Strong!Pass987",
                "confirm_password": "Strong!Pass987",
            },
        )

        assert response.status_code == status.HTTP_201_CREATED

        user = User.objects.get(phone="09123456789")
        assert user.is_active is False

        assert OTP.objects.filter(
            phone=user.phone,
            purpose=OTP.Purpose.REGISTER,
            is_used=False,
        ).exists()

    def test_invalid_phone(self, monkeypatch):
        response = call_view(
            monkeypatch,
            views.RegistrationView,
            {
                "phone": "123456789",
                "password": "Strong!Pass987",
                "confirm_password": "Strong!Pass987",
            },
        )

        assert response.status_code == status.HTTP_400_BAD_REQUEST
        assert User.objects.count() == 0

    def test_password_mismatch(self, monkeypatch):
        response = call_view(
            monkeypatch,
            views.RegistrationView,
            {
                "phone": "09123456789",
                "password": "Strong!Pass987",
                "confirm_password": "Different!Pass987",
            },
        )

        assert response.status_code == status.HTTP_400_BAD_REQUEST
        assert User.objects.count() == 0

    def test_duplicate_phone(self, monkeypatch):
        create_user()

        response = call_view(
            monkeypatch,
            views.RegistrationView,
            {
                "phone": "09123456789",
                "password": "Another!Pass987",
                "confirm_password": "Another!Pass987",
            },
        )

        assert response.status_code == status.HTTP_400_BAD_REQUEST
        assert User.objects.count() == 1

    def test_weak_password(self, monkeypatch):
        response = call_view(
            monkeypatch,
            views.RegistrationView,
            {
                "phone": "09123456789",
                "password": "12345678",
                "confirm_password": "12345678",
            },
        )

        assert response.status_code == status.HTTP_400_BAD_REQUEST
        assert User.objects.count() == 0


@pytest.mark.django_db
class TestVerifyOTPView:

    def setup_method(self):
        self.phone = "09123456789"
        self.user = create_user(self.phone, active=False)

    def test_successful_verification(self, monkeypatch):
        otp = create_otp(self.phone)

        response = call_view(
            monkeypatch,
            views.VerifyOTPView,
            {
                "phone": self.phone,
                "otp_code": otp.otp_code,
            },
        )

        self.user.refresh_from_db()
        otp.refresh_from_db()

        assert response.status_code == status.HTTP_200_OK
        assert self.user.is_active is True
        assert otp.is_used is True

    def test_unknown_phone(self, monkeypatch):
        response = call_view(
            monkeypatch,
            views.VerifyOTPView,
            {
                "phone": "09999999999",
                "otp_code": "123456",
            },
        )

        assert response.status_code == status.HTTP_400_BAD_REQUEST

    def test_already_active_user(self, monkeypatch):
        self.user.is_active = True
        self.user.save(update_fields=["is_active"])

        create_otp(self.phone)

        response = call_view(
            monkeypatch,
            views.VerifyOTPView,
            {
                "phone": self.phone,
                "otp_code": "123456",
            },
        )

        assert response.status_code == status.HTTP_400_BAD_REQUEST

    def test_invalid_otp(self, monkeypatch):
        response = call_view(
            monkeypatch,
            views.VerifyOTPView,
            {
                "phone": self.phone,
                "otp_code": "999999",
            },
        )

        assert response.status_code == status.HTTP_400_BAD_REQUEST
        self.user.refresh_from_db()
        assert self.user.is_active is False

    def test_expired_otp(self, monkeypatch):
        otp = create_otp(self.phone, expired=True)

        response = call_view(
            monkeypatch,
            views.VerifyOTPView,
            {
                "phone": self.phone,
                "otp_code": otp.otp_code,
            },
        )

        assert response.status_code == status.HTTP_400_BAD_REQUEST

        self.user.refresh_from_db()
        otp.refresh_from_db()

        assert self.user.is_active is False
        assert otp.is_used is False

    def test_otp_with_wrong_purpose(self, monkeypatch):
        create_otp(
            self.phone,
            purpose=OTP.Purpose.PASSWORD_RESET,
        )

        response = call_view(
            monkeypatch,
            views.VerifyOTPView,
            {
                "phone": self.phone,
                "otp_code": "123456",
            },
        )

        assert response.status_code == status.HTTP_400_BAD_REQUEST


@pytest.mark.django_db
class TestResendOTPView:

    def setup_method(self):
        self.phone = "09123456789"
        self.user = create_user(self.phone, active=False)

    def test_successful_resend(self, monkeypatch):
        old_otp = create_otp(self.phone)

        response = call_view(
            monkeypatch,
            views.ResendOTPView,
            {"phone": self.phone},
        )

        old_otp.refresh_from_db()

        new_otp = OTP.objects.filter(
            phone=self.phone,
            purpose=OTP.Purpose.REGISTER,
        ).order_by("-created_at").first()

        assert response.status_code == status.HTTP_200_OK
        assert old_otp.is_used is True
        assert new_otp is not None
        assert new_otp.is_used is False

    def test_unknown_phone(self, monkeypatch):
        response = call_view(
            monkeypatch,
            views.ResendOTPView,
            {"phone": "09999999999"},
        )

        assert response.status_code == status.HTTP_400_BAD_REQUEST

    def test_active_user(self, monkeypatch):
        self.user.is_active = True
        self.user.save(update_fields=["is_active"])

        response = call_view(
            monkeypatch,
            views.ResendOTPView,
            {"phone": self.phone},
        )

        assert response.status_code == status.HTTP_400_BAD_REQUEST

    def test_invalid_phone(self, monkeypatch):
        response = call_view(
            monkeypatch,
            views.ResendOTPView,
            {"phone": "123456789"},
        )

        assert response.status_code == status.HTTP_400_BAD_REQUEST


@pytest.mark.django_db
class TestLoginApiView:

    def setup_method(self):
        self.user = create_user()

    def test_successful_login(self, monkeypatch):
        response = call_view(
            monkeypatch,
            views.LoginApiView,
            {
                "phone": self.user.phone,
                "password": "Strong!Pass987",
            },
        )

        assert response.status_code == status.HTTP_200_OK
        assert "access" in response.data
        assert "refresh" in response.data

    def test_wrong_password(self, monkeypatch):
        response = call_view(
            monkeypatch,
            views.LoginApiView,
            {
                "phone": self.user.phone,
                "password": "WrongPassword123",
            },
        )

        assert response.status_code == status.HTTP_401_UNAUTHORIZED

    def test_unknown_phone(self, monkeypatch):
        response = call_view(
            monkeypatch,
            views.LoginApiView,
            {
                "phone": "09999999999",
                "password": "Strong!Pass987",
            },
        )

        assert response.status_code == status.HTTP_401_UNAUTHORIZED

    def test_inactive_user(self, monkeypatch):
        self.user.is_active = False
        self.user.save(update_fields=["is_active"])

        response = call_view(
            monkeypatch,
            views.LoginApiView,
            {
                "phone": self.user.phone,
                "password": "Strong!Pass987",
            },
        )

        assert response.status_code == status.HTTP_401_UNAUTHORIZED


@pytest.mark.django_db
class TestCustomTokenRefreshView:

    def setup_method(self):
        self.user = create_user()
        self.refresh = RefreshToken.for_user(self.user)

    def test_successful_refresh(self, monkeypatch):
        response = call_view(
            monkeypatch,
            views.CustomTokenRefreshView,
            {"refresh": str(self.refresh)},
        )

        assert response.status_code == status.HTTP_200_OK
        assert "access" in response.data

    def test_invalid_refresh_token(self, monkeypatch):
        response = call_view(
            monkeypatch,
            views.CustomTokenRefreshView,
            {"refresh": "invalid-token"},
        )

        assert response.status_code == status.HTTP_401_UNAUTHORIZED

    def test_missing_refresh_token(self, monkeypatch):
        response = call_view(
            monkeypatch,
            views.CustomTokenRefreshView,
            {},
        )

        assert response.status_code == status.HTTP_400_BAD_REQUEST


@pytest.mark.django_db
class TestCustomTokenVerifyView:

    def setup_method(self):
        self.user = create_user()
        self.refresh = RefreshToken.for_user(self.user)

    def test_valid_token(self, monkeypatch):
        response = call_view(
            monkeypatch,
            views.CustomTokenVerifyView,
            {"token": str(self.refresh.access_token)},
        )

        assert response.status_code == status.HTTP_200_OK

    def test_invalid_token(self, monkeypatch):
        response = call_view(
            monkeypatch,
            views.CustomTokenVerifyView,
            {"token": "invalid-token"},
        )

        assert response.status_code == status.HTTP_401_UNAUTHORIZED

    def test_missing_token(self, monkeypatch):
        response = call_view(
            monkeypatch,
            views.CustomTokenVerifyView,
            {},
        )

        assert response.status_code == status.HTTP_400_BAD_REQUEST


@pytest.mark.django_db
class TestLogoutView:

    def setup_method(self):
        self.user = create_user()
        self.refresh = RefreshToken.for_user(self.user)

    def test_successful_logout(self, monkeypatch):
        token = str(self.refresh)

        response = call_view(
            monkeypatch,
            views.LogoutView,
            {"refresh": token},
            user=self.user,
        )

        assert response.status_code == status.HTTP_200_OK
        assert BlacklistedToken.objects.filter(
            token__jti=self.refresh["jti"]
        ).exists()

    def test_logout_without_authentication(self, monkeypatch):
        response = call_view(
            monkeypatch,
            views.LogoutView,
            {"refresh": str(self.refresh)},
        )

        assert response.status_code == status.HTTP_401_UNAUTHORIZED

    def test_logout_with_invalid_refresh_token(self, monkeypatch):
        response = call_view(
            monkeypatch,
            views.LogoutView,
            {"refresh": "invalid-token"},
            user=self.user,
        )

        assert response.status_code == status.HTTP_401_UNAUTHORIZED


@pytest.mark.django_db
class TestPasswordResetRequestView:

    def setup_method(self):
        self.user = create_user()

    def test_active_user(self, monkeypatch):
        response = call_view(
            monkeypatch,
            views.PasswordResetRequestView,
            {"phone": self.user.phone},
        )

        assert response.status_code == status.HTTP_200_OK

        assert OTP.objects.filter(
            phone=self.user.phone,
            purpose=OTP.Purpose.PASSWORD_RESET,
            is_used=False,
        ).exists()

    def test_unknown_phone(self, monkeypatch):
        response = call_view(
            monkeypatch,
            views.PasswordResetRequestView,
            {"phone": "09999999999"},
        )

        assert response.status_code == status.HTTP_200_OK
        assert OTP.objects.count() == 0

    def test_inactive_user(self, monkeypatch):
        self.user.is_active = False
        self.user.save(update_fields=["is_active"])

        response = call_view(
            monkeypatch,
            views.PasswordResetRequestView,
            {"phone": self.user.phone},
        )

        assert response.status_code == status.HTTP_200_OK
        assert OTP.objects.count() == 0

    def test_previous_otps_are_invalidated(self, monkeypatch):
        old_otp = create_otp(
            self.user.phone,
            purpose=OTP.Purpose.PASSWORD_RESET,
        )

        response = call_view(
            monkeypatch,
            views.PasswordResetRequestView,
            {"phone": self.user.phone},
        )

        old_otp.refresh_from_db()

        assert response.status_code == status.HTTP_200_OK
        assert old_otp.is_used is True

        assert OTP.objects.filter(
            phone=self.user.phone,
            purpose=OTP.Purpose.PASSWORD_RESET,
            is_used=False,
        ).count() == 1

    def test_invalid_phone(self, monkeypatch):
        response = call_view(
            monkeypatch,
            views.PasswordResetRequestView,
            {"phone": "123456789"},
        )

        assert response.status_code == status.HTTP_400_BAD_REQUEST


@pytest.mark.django_db
class TestPasswordResetVerifyView:

    def setup_method(self):
        self.user = create_user()

    def test_valid_otp(self, monkeypatch):
        otp = create_otp(
            self.user.phone,
            purpose=OTP.Purpose.PASSWORD_RESET,
        )

        response = call_view(
            monkeypatch,
            views.PasswordResetVerifyView,
            {
                "phone": self.user.phone,
                "otp_code": otp.otp_code,
            },
        )

        assert response.status_code == status.HTTP_200_OK

    def test_unknown_phone(self, monkeypatch):
        response = call_view(
            monkeypatch,
            views.PasswordResetVerifyView,
            {
                "phone": "09999999999",
                "otp_code": "123456",
            },
        )

        assert response.status_code == status.HTTP_400_BAD_REQUEST

    def test_invalid_otp(self, monkeypatch):
        response = call_view(
            monkeypatch,
            views.PasswordResetVerifyView,
            {
                "phone": self.user.phone,
                "otp_code": "999999",
            },
        )

        assert response.status_code == status.HTTP_400_BAD_REQUEST

    def test_expired_otp(self, monkeypatch):
        otp = create_otp(
            self.user.phone,
            purpose=OTP.Purpose.PASSWORD_RESET,
            expired=True,
        )

        response = call_view(
            monkeypatch,
            views.PasswordResetVerifyView,
            {
                "phone": self.user.phone,
                "otp_code": otp.otp_code,
            },
        )

        assert response.status_code == status.HTTP_400_BAD_REQUEST

    def test_used_otp(self, monkeypatch):
        otp = create_otp(
            self.user.phone,
            purpose=OTP.Purpose.PASSWORD_RESET,
        )
        otp.is_used = True
        otp.save(update_fields=["is_used"])

        response = call_view(
            monkeypatch,
            views.PasswordResetVerifyView,
            {
                "phone": self.user.phone,
                "otp_code": otp.otp_code,
            },
        )

        assert response.status_code == status.HTTP_400_BAD_REQUEST

    def test_inactive_user(self, monkeypatch):
        self.user.is_active = False
        self.user.save(update_fields=["is_active"])

        create_otp(
            self.user.phone,
            purpose=OTP.Purpose.PASSWORD_RESET,
        )

        response = call_view(
            monkeypatch,
            views.PasswordResetVerifyView,
            {
                "phone": self.user.phone,
                "otp_code": "123456",
            },
        )

        assert response.status_code == status.HTTP_400_BAD_REQUEST


@pytest.mark.django_db
class TestPasswordResetConfirmView:

    def setup_method(self):
        self.user = create_user()

    def test_successful_password_reset(self, monkeypatch):
        otp = create_otp(
            self.user.phone,
            purpose=OTP.Purpose.PASSWORD_RESET,
        )

        response = call_view(
            monkeypatch,
            views.PasswordResetConfirmView,
            {
                "phone": self.user.phone,
                "otp_code": otp.otp_code,
                "password": "New!Password987",
                "confirm_password": "New!Password987",
            },
        )

        self.user.refresh_from_db()
        otp.refresh_from_db()

        assert response.status_code == status.HTTP_200_OK
        assert self.user.check_password("New!Password987")
        assert otp.is_used is True

    def test_unknown_phone(self, monkeypatch):
        response = call_view(
            monkeypatch,
            views.PasswordResetConfirmView,
            {
                "phone": "09999999999",
                "otp_code": "123456",
                "password": "New!Password987",
                "confirm_password": "New!Password987",
            },
        )

        assert response.status_code == status.HTTP_400_BAD_REQUEST

    def test_invalid_otp(self, monkeypatch):
        response = call_view(
            monkeypatch,
            views.PasswordResetConfirmView,
            {
                "phone": self.user.phone,
                "otp_code": "999999",
                "password": "New!Password987",
                "confirm_password": "New!Password987",
            },
        )

        assert response.status_code == status.HTTP_400_BAD_REQUEST
        self.user.refresh_from_db()
        assert self.user.check_password("Strong!Pass987")

    def test_expired_otp(self, monkeypatch):
        otp = create_otp(
            self.user.phone,
            purpose=OTP.Purpose.PASSWORD_RESET,
            expired=True,
        )

        response = call_view(
            monkeypatch,
            views.PasswordResetConfirmView,
            {
                "phone": self.user.phone,
                "otp_code": otp.otp_code,
                "password": "New!Password987",
                "confirm_password": "New!Password987",
            },
        )

        assert response.status_code == status.HTTP_400_BAD_REQUEST

        self.user.refresh_from_db()
        otp.refresh_from_db()

        assert self.user.check_password("Strong!Pass987")
        assert otp.is_used is False

    def test_used_otp(self, monkeypatch):
        otp = create_otp(
            self.user.phone,
            purpose=OTP.Purpose.PASSWORD_RESET,
        )
        otp.is_used = True
        otp.save(update_fields=["is_used"])

        response = call_view(
            monkeypatch,
            views.PasswordResetConfirmView,
            {
                "phone": self.user.phone,
                "otp_code": otp.otp_code,
                "password": "New!Password987",
                "confirm_password": "New!Password987",
            },
        )

        assert response.status_code == status.HTTP_400_BAD_REQUEST

    def test_password_mismatch(self, monkeypatch):
        otp = create_otp(
            self.user.phone,
            purpose=OTP.Purpose.PASSWORD_RESET,
        )

        response = call_view(
            monkeypatch,
            views.PasswordResetConfirmView,
            {
                "phone": self.user.phone,
                "otp_code": otp.otp_code,
                "password": "New!Password987",
                "confirm_password": "Different!Password987",
            },
        )

        assert response.status_code == status.HTTP_400_BAD_REQUEST

    def test_inactive_user(self, monkeypatch):
        self.user.is_active = False
        self.user.save(update_fields=["is_active"])

        create_otp(
            self.user.phone,
            purpose=OTP.Purpose.PASSWORD_RESET,
        )

        response = call_view(
            monkeypatch,
            views.PasswordResetConfirmView,
            {
                "phone": self.user.phone,
                "otp_code": "123456",
                "password": "New!Password987",
                "confirm_password": "New!Password987",
            },
        )

        assert response.status_code == status.HTTP_400_BAD_REQUEST


@pytest.mark.django_db
class TestPasswordChangeView:

    def setup_method(self):
        self.user = create_user()

    def test_successful_password_change(self, monkeypatch):
        response = call_view(
            monkeypatch,
            views.PasswordChangeView,
            {
                "old_password": "Strong!Pass987",
                "new_password": "New!Password987",
                "confirm_new_password": "New!Password987",
            },
            user=self.user,
        )

        self.user.refresh_from_db()

        assert response.status_code == status.HTTP_200_OK
        assert self.user.check_password("New!Password987")

    def test_wrong_old_password(self, monkeypatch):
        response = call_view(
            monkeypatch,
            views.PasswordChangeView,
            {
                "old_password": "WrongPassword123",
                "new_password": "New!Password987",
                "confirm_new_password": "New!Password987",
            },
            user=self.user,
        )

        self.user.refresh_from_db()

        assert response.status_code == status.HTTP_400_BAD_REQUEST
        assert self.user.check_password("Strong!Pass987")

    def test_password_mismatch(self, monkeypatch):
        response = call_view(
            monkeypatch,
            views.PasswordChangeView,
            {
                "old_password": "Strong!Pass987",
                "new_password": "New!Password987",
                "confirm_new_password": "Different!Password987",
            },
            user=self.user,
        )

        assert response.status_code == status.HTTP_400_BAD_REQUEST

    def test_weak_new_password(self, monkeypatch):
        response = call_view(
            monkeypatch,
            views.PasswordChangeView,
            {
                "old_password": "Strong!Pass987",
                "new_password": "12345678",
                "confirm_new_password": "12345678",
            },
            user=self.user,
        )

        assert response.status_code == status.HTTP_400_BAD_REQUEST

    def test_unauthenticated_user(self, monkeypatch):
        response = call_view(
            monkeypatch,
            views.PasswordChangeView,
            {
                "old_password": "Strong!Pass987",
                "new_password": "New!Password987",
                "confirm_new_password": "New!Password987",
            },
        )

        assert response.status_code == status.HTTP_401_UNAUTHORIZED


@pytest.mark.django_db
class TestPhoneChangeRequestView:

    def setup_method(self):
        self.user = create_user()

    def test_successful_phone_change_request(self, monkeypatch):
        response = call_view(
            monkeypatch,
            views.PhoneChangeRequestView,
            {"new_phone": "09987654321"},
            user=self.user,
        )

        assert response.status_code == status.HTTP_200_OK

        assert OTP.objects.filter(
            user=self.user,
            phone="09987654321",
            purpose=OTP.Purpose.CHANGE_PHONE,
            is_used=False,
        ).exists()

    def test_same_phone(self, monkeypatch):
        response = call_view(
            monkeypatch,
            views.PhoneChangeRequestView,
            {"new_phone": self.user.phone},
            user=self.user,
        )

        assert response.status_code == status.HTTP_400_BAD_REQUEST
        assert OTP.objects.count() == 0

    def test_phone_already_registered(self, monkeypatch):
        create_user(phone="09987654321")

        response = call_view(
            monkeypatch,
            views.PhoneChangeRequestView,
            {"new_phone": "09987654321"},
            user=self.user,
        )

        assert response.status_code == status.HTTP_400_BAD_REQUEST
        assert OTP.objects.count() == 0

    def test_previous_otps_are_invalidated(self, monkeypatch):
        old_otp = create_otp(
            "09987654321",
            purpose=OTP.Purpose.CHANGE_PHONE,
            user=self.user,
        )

        response = call_view(
            monkeypatch,
            views.PhoneChangeRequestView,
            {"new_phone": "09876543210"},
            user=self.user,
        )

        old_otp.refresh_from_db()

        assert response.status_code == status.HTTP_200_OK
        assert old_otp.is_used is True

        assert OTP.objects.filter(
            user=self.user,
            purpose=OTP.Purpose.CHANGE_PHONE,
            is_used=False,
        ).count() == 1

    def test_unauthenticated_user(self, monkeypatch):
        response = call_view(
            monkeypatch,
            views.PhoneChangeRequestView,
            {"new_phone": "09987654321"},
        )

        assert response.status_code == status.HTTP_401_UNAUTHORIZED


@pytest.mark.django_db
class TestPhoneChangeVerifyView:

    def setup_method(self):
        self.user = create_user()
        self.new_phone = "09987654321"

    def test_successful_phone_change(self, monkeypatch):
        otp = create_otp(
            self.new_phone,
            purpose=OTP.Purpose.CHANGE_PHONE,
            user=self.user,
        )

        response = call_view(
            monkeypatch,
            views.PhoneChangeVerifyView,
            {
                "new_phone": self.new_phone,
                "otp_code": otp.otp_code,
            },
            user=self.user,
        )

        self.user.refresh_from_db()
        otp.refresh_from_db()

        assert response.status_code == status.HTTP_200_OK
        assert self.user.phone == self.new_phone
        assert otp.is_used is True

    def test_invalid_otp(self, monkeypatch):
        response = call_view(
            monkeypatch,
            views.PhoneChangeVerifyView,
            {
                "new_phone": self.new_phone,
                "otp_code": "999999",
            },
            user=self.user,
        )

        self.user.refresh_from_db()

        assert response.status_code == status.HTTP_400_BAD_REQUEST
        assert self.user.phone == "09123456789"

    def test_expired_otp(self, monkeypatch):
        otp = create_otp(
            self.new_phone,
            purpose=OTP.Purpose.CHANGE_PHONE,
            user=self.user,
            expired=True,
        )

        response = call_view(
            monkeypatch,
            views.PhoneChangeVerifyView,
            {
                "new_phone": self.new_phone,
                "otp_code": otp.otp_code,
            },
            user=self.user,
        )

        self.user.refresh_from_db()
        otp.refresh_from_db()

        assert response.status_code == status.HTTP_400_BAD_REQUEST
        assert self.user.phone == "09123456789"
        assert otp.is_used is False

    def test_used_otp(self, monkeypatch):
        otp = create_otp(
            self.new_phone,
            purpose=OTP.Purpose.CHANGE_PHONE,
            user=self.user,
        )
        otp.is_used = True
        otp.save(update_fields=["is_used"])

        response = call_view(
            monkeypatch,
            views.PhoneChangeVerifyView,
            {
                "new_phone": self.new_phone,
                "otp_code": otp.otp_code,
            },
            user=self.user,
        )

        assert response.status_code == status.HTTP_400_BAD_REQUEST

    def test_phone_already_registered(self, monkeypatch):
        create_user(phone=self.new_phone)

        otp = create_otp(
            self.new_phone,
            purpose=OTP.Purpose.CHANGE_PHONE,
            user=self.user,
        )

        response = call_view(
            monkeypatch,
            views.PhoneChangeVerifyView,
            {
                "new_phone": self.new_phone,
                "otp_code": otp.otp_code,
            },
            user=self.user,
        )

        assert response.status_code == status.HTTP_400_BAD_REQUEST

        self.user.refresh_from_db()
        assert self.user.phone == "09123456789"

    def test_same_phone(self, monkeypatch):
        response = call_view(
            monkeypatch,
            views.PhoneChangeVerifyView,
            {
                "new_phone": self.user.phone,
                "otp_code": "123456",
            },
            user=self.user,
        )

        assert response.status_code == status.HTTP_400_BAD_REQUEST

    def test_unauthenticated_user(self, monkeypatch):
        response = call_view(
            monkeypatch,
            views.PhoneChangeVerifyView,
            {
                "new_phone": self.new_phone,
                "otp_code": "123456",
            },
        )

        assert response.status_code == status.HTTP_401_UNAUTHORIZED