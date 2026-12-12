from rest_framework.throttling import AnonRateThrottle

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