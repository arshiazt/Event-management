from django.db import models
from django.contrib.auth.models import (
    AbstractBaseUser,
    BaseUserManager,
    PermissionsMixin,)
from django.core.validators import RegexValidator
import random

# Create your models here.

phone_validator = RegexValidator(
    regex=r"\A09[0-9]{9}\Z",
    message="Enter a valid phone number."
)

class UserManager(BaseUserManager):

    def _create_user(self, phone, password=None, **extra_fields):

        if not phone:
            raise ValueError("Phone number is required.")

        if not password:
            raise ValueError("Password is required.")

        user = self.model(
            phone=phone,
            **extra_fields
        )

        user.set_password(password)
        user.full_clean()
        user.save(using=self._db)

        return user

    def create_user(self, phone, password=None, **extra_fields):

        extra_fields.setdefault("role", "customer")
        extra_fields.setdefault("is_staff", False)
        extra_fields.setdefault("is_superuser", False)
        extra_fields.setdefault("is_active", False)

        if extra_fields.get("role") != "customer":
            raise ValueError("User must have role=customer.")

        if extra_fields.get("is_staff") is not False:
            raise ValueError("User must have is_staff=False.")

        if extra_fields.get("is_superuser") is not False:
            raise ValueError("User must have is_superuser=False.")

        if extra_fields.get("is_active") is not False:
            raise ValueError("User must have is_active=False.")

        return self._create_user(phone, password, **extra_fields)

    def create_superuser(self, phone, password=None, **extra_fields):

        extra_fields.setdefault("role", "admin")
        extra_fields.setdefault("is_active", True)
        extra_fields.setdefault("is_staff", True)
        extra_fields.setdefault("is_superuser", True)

        if extra_fields.get("role") != "admin":
            raise ValueError("Superuser must have role=admin.")

        if extra_fields.get("is_active") is not True:
            raise ValueError("Superuser must have is_active=True.")

        if extra_fields.get("is_staff") is not True:
            raise ValueError("Superuser must have is_staff=True.")

        if extra_fields.get("is_superuser") is not True:
            raise ValueError("Superuser must have is_superuser=True.")

        return self._create_user(phone, password, **extra_fields)

class User(AbstractBaseUser, PermissionsMixin):

    class Role(models.TextChoices):
        ADMIN = "admin", "Admin"
        CUSTOMER = "customer", "Customer"
        ORGANIZER = "organizer", "Organizer"

    phone = models.CharField(
        max_length=11,
        unique=True,
        validators=[phone_validator],
    )

    role = models.CharField(
        max_length=10,
        choices=Role.choices,
        default=Role.CUSTOMER
    )

    is_active = models.BooleanField(default=False)
    is_staff = models.BooleanField(default=False)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    objects = UserManager()

    USERNAME_FIELD = "phone"
    REQUIRED_FIELDS = []

    def __str__(self):
        return self.phone

class OTP(models.Model):

    class Purpose(models.TextChoices):
        REGISTER = "register", "Register"
        PASSWORD_RESET = "password_reset", "Password Reset"
        CHANGE_PHONE = "change_phone", "Change Phone"

    user = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name='otps',
        null=True,
        blank=True
    )

    phone = models.CharField(max_length=11, validators=[phone_validator])
    otp_code = models.CharField(max_length=6)
    purpose = models.CharField(
        max_length=20,
        choices=Purpose.choices
    )
    created_at = models.DateTimeField(auto_now_add=True)
    is_used = models.BooleanField(default=False)

    def generate_otp(self):
        self.otp_code = str(random.randint(100000, 999999))
        self.is_used = False
        self.save()
        return self.otp_code

    def __str__(self):
        return f"{self.phone} - {self.purpose}"