import pytest
from django.core.exceptions import ValidationError
from unittest.mock import patch

from accounts.models import User, OTP


@pytest.mark.django_db
class TestUserManager:

    def test_create_user_successfully(self):
        user = User.objects.create_user(
            phone="09123456789",
            password="TestPassword123"
        )

        assert user.phone == "09123456789"
        assert user.role == User.Role.CUSTOMER
        assert user.is_active is False
        assert user.is_staff is False
        assert user.is_superuser is False

    def test_create_user_password_is_hashed(self):
        user = User.objects.create_user(
            phone="09123456789",
            password="TestPassword123"
        )

        assert user.password != "TestPassword123"
        assert user.check_password("TestPassword123")

    def test_create_user_without_phone(self):
        with pytest.raises(ValueError):
            User.objects.create_user(
                phone="",
                password="TestPassword123"
            )

    def test_create_user_without_password(self):
        with pytest.raises(ValueError):
            User.objects.create_user(
                phone="09123456789"
            )

    def test_create_user_with_invalid_phone(self):
        with pytest.raises(ValidationError):
            User.objects.create_user(
                phone="123456789",
                password="TestPassword123"
            )

    def test_create_user_with_invalid_role(self):
        with pytest.raises(ValueError):
            User.objects.create_user(
                phone="09123456789",
                password="TestPassword123",
                role=User.Role.ORGANIZER
            )

    def test_create_user_with_is_staff_true(self):
        with pytest.raises(ValueError):
            User.objects.create_user(
                phone="09123456789",
                password="TestPassword123",
                is_staff=True
            )

    def test_create_user_with_is_superuser_true(self):
        with pytest.raises(ValueError):
            User.objects.create_user(
                phone="09123456789",
                password="TestPassword123",
                is_superuser=True
            )

    def test_create_user_with_is_active_true(self):
        with pytest.raises(ValueError):
            User.objects.create_user(
                phone="09123456789",
                password="TestPassword123",
                is_active=True
            )

    def test_create_superuser_successfully(self):
        user = User.objects.create_superuser(
            phone="09123456789",
            password="TestPassword123"
        )

        assert user.role == User.Role.ADMIN
        assert user.is_active is True
        assert user.is_staff is True
        assert user.is_superuser is True

    def test_create_superuser_with_invalid_role(self):
        with pytest.raises(ValueError):
            User.objects.create_superuser(
                phone="09123456789",
                password="TestPassword123",
                role=User.Role.CUSTOMER
            )

    def test_create_superuser_with_is_active_false(self):
        with pytest.raises(ValueError):
            User.objects.create_superuser(
                phone="09123456789",
                password="TestPassword123",
                is_active=False
            )

    def test_create_superuser_with_is_staff_false(self):
        with pytest.raises(ValueError):
            User.objects.create_superuser(
                phone="09123456789",
                password="TestPassword123",
                is_staff=False
            )

    def test_create_superuser_with_is_superuser_false(self):
        with pytest.raises(ValueError):
            User.objects.create_superuser(
                phone="09123456789",
                password="TestPassword123",
                is_superuser=False
            )


@pytest.mark.django_db
class TestUserModel:

    @pytest.fixture(autouse=True)
    def setup(self):
        self.user = User.objects.create_user(
            phone="09123456789",
            password="TestPassword123"
        )

    def test_user_str(self):
        assert str(self.user) == self.user.phone

    def test_user_default_role(self):
        assert self.user.role == User.Role.CUSTOMER

    def test_user_default_is_active(self):
        assert self.user.is_active is False

    def test_user_default_is_staff(self):
        assert self.user.is_staff is False

    def test_user_phone_validation(self):
        user = User(
            phone="123456789",
            role=User.Role.CUSTOMER
        )

        with pytest.raises(ValidationError):
            user.full_clean()

    def test_user_phone_must_be_unique(self):
        user = User(
            phone=self.user.phone,
            role=User.Role.CUSTOMER
        )

        with pytest.raises(ValidationError):
            user.full_clean()

    def test_user_created_at(self):
        assert self.user.created_at is not None

    def test_user_updated_at(self):
        assert self.user.updated_at is not None

    def test_user_updated_at_changes_after_save(self):
        old_updated_at = self.user.updated_at

        self.user.role = User.Role.ORGANIZER
        self.user.save()
        self.user.refresh_from_db()

        assert self.user.updated_at >= old_updated_at

    @pytest.mark.parametrize(
        "role",
        [
            User.Role.ADMIN,
            User.Role.CUSTOMER,
            User.Role.ORGANIZER
        ]
    )
    def test_user_valid_roles(self, role):
        user = User(
            phone="09987654321",
            role=role
        )
        user.set_password("TestPassword123")

        user.full_clean()

        assert user.role == role


@pytest.mark.django_db
class TestOTPModel:

    @pytest.fixture(autouse=True)
    def setup(self):
        self.user = User.objects.create_user(
            phone="09123456789",
            password="TestPassword123"
        )

    def test_create_otp_without_user(self):
        otp = OTP(
            phone="09123456789",
            purpose=OTP.Purpose.REGISTER
        )

        otp.generate_otp()

        assert otp.user is None

    def test_create_otp_with_user(self):
        otp = OTP(
            user=self.user,
            phone=self.user.phone,
            purpose=OTP.Purpose.REGISTER
        )

        otp.generate_otp()

        assert otp.user == self.user

    def test_generate_otp_returns_six_digits(self):
        otp = OTP(
            phone="09123456789",
            purpose=OTP.Purpose.REGISTER
        )

        otp_code = otp.generate_otp()

        assert len(otp_code) == 6
        assert otp_code.isdigit()

    @patch("accounts.models.random.randint")
    def test_generate_otp_uses_random_number(self, mock_randint):
        mock_randint.return_value = 123456

        otp = OTP(
            phone="09123456789",
            purpose=OTP.Purpose.REGISTER
        )

        otp_code = otp.generate_otp()

        assert otp_code == "123456"
        mock_randint.assert_called_once_with(100000, 999999)

    def test_generate_otp_saves_object(self):
        otp = OTP(
            phone="09123456789",
            purpose=OTP.Purpose.REGISTER
        )

        otp.generate_otp()

        assert otp.pk is not None
        assert OTP.objects.filter(pk=otp.pk).exists()

    def test_generate_otp_sets_is_used_false(self):
        otp = OTP(
            phone="09123456789",
            purpose=OTP.Purpose.REGISTER
        )

        otp.is_used = True
        otp.generate_otp()

        assert otp.is_used is False

    def test_generate_otp_updates_existing_object(self):
        otp = OTP.objects.create(
            phone="09123456789",
            otp_code="123456",
            purpose=OTP.Purpose.REGISTER,
            is_used=True
        )

        otp.generate_otp()
        otp.refresh_from_db()

        assert otp.otp_code != "123456"
        assert otp.is_used is False

    def test_otp_created_at(self):
        otp = OTP(
            phone="09123456789",
            purpose=OTP.Purpose.REGISTER
        )

        otp.generate_otp()

        assert otp.created_at is not None

    def test_otp_phone_validation(self):
        otp = OTP(
            phone="123456789",
            otp_code="123456",
            purpose=OTP.Purpose.REGISTER
        )

        with pytest.raises(ValidationError):
            otp.full_clean()

    @pytest.mark.parametrize(
        "purpose",
        [
            OTP.Purpose.REGISTER,
            OTP.Purpose.PASSWORD_RESET,
            OTP.Purpose.CHANGE_PHONE
        ]
    )
    def test_otp_valid_purposes(self, purpose):
        otp = OTP(
            phone="09123456789",
            otp_code="123456",
            purpose=purpose
        )

        otp.full_clean()
        assert otp.purpose == purpose

    def test_otp_str(self):
        otp = OTP.objects.create(
            phone="09123456789",
            otp_code="123456",
            purpose=OTP.Purpose.REGISTER
        )

        assert str(otp) == "09123456789 - register"

    def test_delete_user_deletes_related_otps(self):
        otp = OTP.objects.create(
            user=self.user,
            phone=self.user.phone,
            otp_code="123456",
            purpose=OTP.Purpose.REGISTER
        )

        self.user.delete()

        assert not OTP.objects.filter(pk=otp.pk).exists()

    def test_otp_user_can_be_null(self):
        otp = OTP.objects.create(
            phone="09123456789",
            otp_code="123456",
            purpose=OTP.Purpose.REGISTER
        )

        assert otp.user is None
