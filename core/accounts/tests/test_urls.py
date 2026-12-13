
import pytest

from django.urls import resolve
from django.conf import settings
from django.core.cache import cache
from django.test import override_settings
from rest_framework.throttling import SimpleRateThrottle

from rest_framework.test import APIClient

from accounts.models import User
from accounts.api.v1 import views


BASE_URL = "/accounts/api/v1/"


@pytest.mark.django_db
class TestAccountsURLResolution:

    @pytest.mark.parametrize(
        "url, expected_view",
        [
            ("register/", views.RegistrationView),
            ("verify-otp/", views.VerifyOTPView),
            ("resend-otp/", views.ResendOTPView),
            ("token/", views.LoginApiView),
            ("token/refresh/", views.CustomTokenRefreshView),
            ("token/verify/", views.CustomTokenVerifyView),
            ("logout/", views.LogoutView),
            ("password/reset/", views.PasswordResetRequestView),
            ("password/reset/verify/", views.PasswordResetVerifyView),
            ("password/reset/confirm/", views.PasswordResetConfirmView),
            ("password/change/", views.PasswordChangeView),
            ("phone/change/", views.PhoneChangeRequestView),
            ("phone/change/verify/", views.PhoneChangeVerifyView),
        ],
    )
    def test_url_resolves_to_correct_view(self, url, expected_view):
        match = resolve(BASE_URL + url)

        assert match.func.view_class == expected_view


@pytest.mark.django_db
class TestAccountsURLThrottling:

    
    @pytest.fixture(autouse=True)
    def setup(self, monkeypatch):
        self.client = APIClient()

        self.user = User.objects.create_user(
            phone="09123456789",
            password="Strong!Pass987",
        )
        self.user.is_active = True
        self.user.save(update_fields=["is_active"])

        cache.clear()

        # تمام Throttleها در این تست یک درخواست در دقیقه مجاز دارند.
        throttle_classes = [
            views.RegisterThrottle,
            views.VerifyOTPThrottle,
            views.ResendOTPThrottle,
            views.LoginThrottle,
            views.TokenRefreshThrottle,
            views.TokenVerifyThrottle,
            views.PasswordResetRequestThrottle,
            views.PasswordResetVerifyThrottle,
            views.PasswordResetConfirmThrottle,
            views.PasswordChangeThrottle,
            views.PhoneChangeRequestThrottle,
            views.PhoneChangeVerifyThrottle,
        ]

        for throttle_class in throttle_classes:
            monkeypatch.setattr(
                throttle_class,
                "get_rate",
                lambda self: "1/minute",
            )

        yield
        cache.clear()


    @pytest.mark.parametrize(
        "url, authenticated",
        [
            ("register/", False),
            ("verify-otp/", False),
            ("resend-otp/", False),
            ("token/", False),
            ("token/refresh/", False),
            ("token/verify/", False),
            ("password/reset/", False),
            ("password/reset/verify/", False),
            ("password/reset/confirm/", False),
            ("password/change/", True),
            ("phone/change/", True),
            ("phone/change/verify/", True),
        ],
    )
    def test_endpoint_throttling(self, url, authenticated):
        if authenticated:
            self.client.force_authenticate(user=self.user)

        endpoint = BASE_URL + url

        first_response = self.client.post(
            endpoint,
            {},
            format="json",
        )

        second_response = self.client.post(
            endpoint,
            {},
            format="json",
        )

        assert first_response.status_code != 429
        assert second_response.status_code == 429
