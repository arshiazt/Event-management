
import pytest
from types import SimpleNamespace

from django.contrib.auth import get_user_model
from rest_framework.exceptions import AuthenticationFailed

from accounts.api.v1.serializers import (
    RegistrationSerializer,
    VerifyOTPSerializer,
    ResendOTPSerializer,
    LoginSerializer,
    PasswordResetRequestSerializer,
    PasswordResetVerifySerializer,
    PasswordResetConfirmSerializer,
    PasswordChangeSerializer,
    PhoneChangeRequestSerializer,
    PhoneChangeVerifySerializer,
)

User = get_user_model()


@pytest.mark.django_db
class TestRegistrationSerializer:

    def test_valid_data(self):
        serializer = RegistrationSerializer(data={
            "phone": "09123456789",
            "password": "Strong!Pass987",
            "confirm_password": "Strong!Pass987",
        })

        assert serializer.is_valid()

    def test_create_user(self):
        serializer = RegistrationSerializer(data={
            "phone": "09123456789",
            "password": "Strong!Pass987",
            "confirm_password": "Strong!Pass987",
        })

        assert serializer.is_valid()
        user = serializer.save()

        assert user.phone == "09123456789"
        assert user.is_active is False
        assert user.check_password("Strong!Pass987")

    def test_invalid_phone(self):
        serializer = RegistrationSerializer(data={
            "phone": "123456789",
            "password": "Strong!Pass987",
            "confirm_password": "Strong!Pass987",
        })

        assert not serializer.is_valid()
        assert "phone" in serializer.errors

    def test_password_mismatch(self):
        serializer = RegistrationSerializer(data={
            "phone": "09123456789",
            "password": "Strong!Pass987",
            "confirm_password": "Different!Pass987",
        })

        assert not serializer.is_valid()
        assert "confirm_password" in serializer.errors

    def test_short_password(self):
        serializer = RegistrationSerializer(data={
            "phone": "09123456789",
            "password": "Short1",
            "confirm_password": "Short1",
        })

        assert not serializer.is_valid()
        assert "password" in serializer.errors

    def test_weak_password(self):
        serializer = RegistrationSerializer(data={
            "phone": "09123456789",
            "password": "12345678",
            "confirm_password": "12345678",
        })

        assert not serializer.is_valid()
        assert "non_field_errors" in serializer.errors

    def test_duplicate_phone(self):
        User.objects.create_user(
            phone="09123456789",
            password="Strong!Pass987",
        )

        serializer = RegistrationSerializer(data={
            "phone": "09123456789",
            "password": "Another!Pass987",
            "confirm_password": "Another!Pass987",
        })

        assert not serializer.is_valid()
        assert "phone" in serializer.errors

    def test_missing_phone(self):
        serializer = RegistrationSerializer(data={
            "password": "Strong!Pass987",
            "confirm_password": "Strong!Pass987",
        })

        assert not serializer.is_valid()
        assert "phone" in serializer.errors


@pytest.mark.django_db
class TestVerifyOTPSerializer:

    def test_valid_data(self):
        serializer = VerifyOTPSerializer(data={
            "phone": "09123456789",
            "otp_code": "123456",
        })

        assert serializer.is_valid()

    def test_invalid_phone(self):
        serializer = VerifyOTPSerializer(data={
            "phone": "123456789",
            "otp_code": "123456",
        })

        assert not serializer.is_valid()
        assert "phone" in serializer.errors

    def test_invalid_otp_format(self):
        serializer = VerifyOTPSerializer(data={
            "phone": "09123456789",
            "otp_code": "12AB56",
        })

        assert not serializer.is_valid()
        assert "otp_code" in serializer.errors

    def test_short_otp(self):
        serializer = VerifyOTPSerializer(data={
            "phone": "09123456789",
            "otp_code": "123",
        })

        assert not serializer.is_valid()
        assert "otp_code" in serializer.errors

    def test_missing_fields(self):
        serializer = VerifyOTPSerializer(data={})

        assert not serializer.is_valid()
        assert "phone" in serializer.errors
        assert "otp_code" in serializer.errors


@pytest.mark.django_db
class TestResendOTPSerializer:

    def test_valid_data(self):
        serializer = ResendOTPSerializer(data={
            "phone": "09123456789",
        })

        assert serializer.is_valid()

    def test_invalid_phone(self):
        serializer = ResendOTPSerializer(data={
            "phone": "123456789",
        })

        assert not serializer.is_valid()
        assert "phone" in serializer.errors

    def test_missing_phone(self):
        serializer = ResendOTPSerializer(data={})

        assert not serializer.is_valid()
        assert "phone" in serializer.errors


@pytest.mark.django_db
class TestLoginSerializer:

    @pytest.fixture(autouse=True)
    def setup(self):
        self.user = User.objects.create_user(
            phone="09123456789",
            password="Strong!Pass987",
        )

        self.user.is_active = True
        self.user.save(update_fields=["is_active"])

    def test_valid_data(self):
        serializer = LoginSerializer(data={
            "phone": "09123456789",
            "password": "Strong!Pass987",
        })

        assert serializer.is_valid()
        assert "access" in serializer.validated_data
        assert "refresh" in serializer.validated_data

    def test_login_with_wrong_password(self):
        serializer = LoginSerializer(data={
            "phone": self.user.phone,
            "password": "WrongPassword123",
        })

        with pytest.raises(AuthenticationFailed):
            serializer.is_valid(raise_exception=True)

    def test_login_with_unknown_phone(self):
        serializer = LoginSerializer(data={
            "phone": "09999999999",
            "password": "Strong!Pass987",
        })

        with pytest.raises(AuthenticationFailed):
            serializer.is_valid(raise_exception=True)

    def test_login_with_inactive_user(self):
        self.user.is_active = False
        self.user.save(update_fields=["is_active"])

        serializer = LoginSerializer(data={
            "phone": self.user.phone,
            "password": "Strong!Pass987",
        })

        with pytest.raises(AuthenticationFailed):
            serializer.is_valid(raise_exception=True)

    def test_token_custom_claims(self):
        serializer = LoginSerializer(data={
            "phone": self.user.phone,
            "password": "Strong!Pass987",
        })

        assert serializer.is_valid()

        refresh_token = serializer.validated_data["refresh"]
        token = serializer.get_token(self.user)

        assert token["user_id"] == self.user.id
        assert token["phone"] == self.user.phone
        assert token["role"] == self.user.role


@pytest.mark.django_db
class TestPasswordResetRequestSerializer:

    def test_valid_data(self):
        serializer = PasswordResetRequestSerializer(data={
            "phone": "09123456789",
        })

        assert serializer.is_valid()

    def test_invalid_phone(self):
        serializer = PasswordResetRequestSerializer(data={
            "phone": "123456789",
        })

        assert not serializer.is_valid()
        assert "phone" in serializer.errors

    def test_missing_phone(self):
        serializer = PasswordResetRequestSerializer(data={})

        assert not serializer.is_valid()
        assert "phone" in serializer.errors


@pytest.mark.django_db
class TestPasswordResetVerifySerializer:

    def test_valid_data(self):
        serializer = PasswordResetVerifySerializer(data={
            "phone": "09123456789",
            "otp_code": "123456",
        })

        assert serializer.is_valid()

    def test_invalid_phone(self):
        serializer = PasswordResetVerifySerializer(data={
            "phone": "123456789",
            "otp_code": "123456",
        })

        assert not serializer.is_valid()
        assert "phone" in serializer.errors

    def test_invalid_otp(self):
        serializer = PasswordResetVerifySerializer(data={
            "phone": "09123456789",
            "otp_code": "12AB56",
        })

        assert not serializer.is_valid()
        assert "otp_code" in serializer.errors

    def test_short_otp(self):
        serializer = PasswordResetVerifySerializer(data={
            "phone": "09123456789",
            "otp_code": "123",
        })

        assert not serializer.is_valid()
        assert "otp_code" in serializer.errors

    def test_missing_fields(self):
        serializer = PasswordResetVerifySerializer(data={})

        assert not serializer.is_valid()
        assert "phone" in serializer.errors
        assert "otp_code" in serializer.errors


@pytest.mark.django_db
class TestPasswordResetConfirmSerializer:

    @pytest.fixture(autouse=True)
    def setup(self):
        self.user = User.objects.create_user(
            phone="09123456789",
            password="Old!Password987",
        )

        self.user.is_active = True
        self.user.save(update_fields=["is_active"])

    def test_valid_data(self):
        serializer = PasswordResetConfirmSerializer(data={
            "phone": self.user.phone,
            "otp_code": "123456",
            "password": "New!Password987",
            "confirm_password": "New!Password987",
        })

        assert serializer.is_valid()

    def test_password_mismatch(self):
        serializer = PasswordResetConfirmSerializer(data={
            "phone": self.user.phone,
            "otp_code": "123456",
            "password": "New!Password987",
            "confirm_password": "Different!Password987",
        })

        assert not serializer.is_valid()
        assert "confirm_password" in serializer.errors

    def test_short_password(self):
        serializer = PasswordResetConfirmSerializer(data={
            "phone": self.user.phone,
            "otp_code": "123456",
            "password": "Short1",
            "confirm_password": "Short1",
        })

        assert not serializer.is_valid()
        assert "password" in serializer.errors

    def test_weak_password_for_active_user(self):
        serializer = PasswordResetConfirmSerializer(data={
            "phone": self.user.phone,
            "otp_code": "123456",
            "password": "12345678",
            "confirm_password": "12345678",
        })

        assert not serializer.is_valid()
        assert "non_field_errors" in serializer.errors

    def test_unknown_phone(self):
        serializer = PasswordResetConfirmSerializer(data={
            "phone": "09999999999",
            "otp_code": "123456",
            "password": "New!Password987",
            "confirm_password": "New!Password987",
        })

        assert serializer.is_valid()

    def test_inactive_user(self):
        self.user.is_active = False
        self.user.save(update_fields=["is_active"])

        serializer = PasswordResetConfirmSerializer(data={
            "phone": self.user.phone,
            "otp_code": "123456",
            "password": "New!Password987",
            "confirm_password": "New!Password987",
        })

        assert serializer.is_valid()

    def test_invalid_otp(self):
        serializer = PasswordResetConfirmSerializer(data={
            "phone": self.user.phone,
            "otp_code": "ABC123",
            "password": "New!Password987",
            "confirm_password": "New!Password987",
        })

        assert not serializer.is_valid()
        assert "otp_code" in serializer.errors


@pytest.mark.django_db
class TestPasswordChangeSerializer:

    @pytest.fixture(autouse=True)
    def setup(self):
        self.user = User.objects.create_user(
            phone="09123456789",
            password="Old!Password987",
        )

        self.user.is_active = True
        self.user.save(update_fields=["is_active"])

        self.context = {
            "request": SimpleNamespace(user=self.user)
        }

    def test_valid_data(self):
        serializer = PasswordChangeSerializer(
            data={
                "old_password": "Old!Password987",
                "new_password": "New!Password987",
                "confirm_new_password": "New!Password987",
            },
            context=self.context,
        )

        assert serializer.is_valid()

    def test_password_mismatch(self):
        serializer = PasswordChangeSerializer(
            data={
                "old_password": "Old!Password987",
                "new_password": "New!Password987",
                "confirm_new_password": "Different!Password987",
            },
            context=self.context,
        )

        assert not serializer.is_valid()
        assert "confirm_new_password" in serializer.errors

    def test_short_new_password(self):
        serializer = PasswordChangeSerializer(
            data={
                "old_password": "Old!Password987",
                "new_password": "Short1",
                "confirm_new_password": "Short1",
            },
            context=self.context,
        )

        assert not serializer.is_valid()
        assert "new_password" in serializer.errors

    def test_weak_new_password(self):
        serializer = PasswordChangeSerializer(
            data={
                "old_password": "Old!Password987",
                "new_password": "12345678",
                "confirm_new_password": "12345678",
            },
            context=self.context,
        )

        assert not serializer.is_valid()
        assert "non_field_errors" in serializer.errors

    def test_missing_old_password(self):
        serializer = PasswordChangeSerializer(
            data={
                "new_password": "New!Password987",
                "confirm_new_password": "New!Password987",
            },
            context=self.context,
        )

        assert not serializer.is_valid()
        assert "old_password" in serializer.errors


@pytest.mark.django_db
class TestPhoneChangeRequestSerializer:

    def test_valid_data(self):
        serializer = PhoneChangeRequestSerializer(data={
            "new_phone": "09987654321",
        })

        assert serializer.is_valid()

    def test_invalid_phone(self):
        serializer = PhoneChangeRequestSerializer(data={
            "new_phone": "123456789",
        })

        assert not serializer.is_valid()
        assert "new_phone" in serializer.errors

    def test_missing_phone(self):
        serializer = PhoneChangeRequestSerializer(data={})

        assert not serializer.is_valid()
        assert "new_phone" in serializer.errors


@pytest.mark.django_db
class TestPhoneChangeVerifySerializer:

    def test_valid_data(self):
        serializer = PhoneChangeVerifySerializer(data={
            "new_phone": "09987654321",
            "otp_code": "123456",
        })

        assert serializer.is_valid()

    def test_invalid_phone(self):
        serializer = PhoneChangeVerifySerializer(data={
            "new_phone": "123456789",
            "otp_code": "123456",
        })

        assert not serializer.is_valid()
        assert "new_phone" in serializer.errors

    def test_invalid_otp(self):
        serializer = PhoneChangeVerifySerializer(data={
            "new_phone": "09987654321",
            "otp_code": "ABC123",
        })

        assert not serializer.is_valid()
        assert "otp_code" in serializer.errors

    def test_short_otp(self):
        serializer = PhoneChangeVerifySerializer(data={
            "new_phone": "09987654321",
            "otp_code": "123",
        })

        assert not serializer.is_valid()
        assert "otp_code" in serializer.errors

    def test_missing_fields(self):
        serializer = PhoneChangeVerifySerializer(data={})

        assert not serializer.is_valid()
        assert "new_phone" in serializer.errors
        assert "otp_code" in serializer.errors