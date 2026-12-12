from rest_framework.throttling import AnonRateThrottle, UserRateThrottle

class LoginThrottle(AnonRateThrottle):
    scope = 'login'

class RegisterThrottle(AnonRateThrottle):
    scope = 'register'

class VerifyOTPThrottle(AnonRateThrottle):
    scope = 'verify_otp'

class ResendOTPThrottle(AnonRateThrottle):
    scope = 'resend_otp'

class TokenRefreshThrottle(AnonRateThrottle):
    scope = 'token_refresh'

class TokenVerifyThrottle(AnonRateThrottle):
    scope = 'token_verify'

class PasswordResetRequestThrottle(AnonRateThrottle):
    scope = 'password_reset_request'

class PasswordResetVerifyThrottle(AnonRateThrottle):
    scope = 'password_reset_verify'

class PasswordResetConfirmThrottle(AnonRateThrottle):
    scope = 'password_reset_confirm'

class PasswordChangeThrottle(UserRateThrottle):
    scope = 'password_change'

class PhoneChangeRequestThrottle(UserRateThrottle):
    scope = 'phone_change_request'

class PhoneChangeVerifyThrottle(UserRateThrottle):
    scope = 'phone_change_verify'