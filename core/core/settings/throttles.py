THROTTLE_RATES = {
    # Global
    'anon': '20/min',
    'user': '100/min',

    # Accounts - Authentication
    'login': '5/min',
    'register': '3/min',
    'verify_otp': '5/min',
    'resend_otp': '3/min',
    'token_refresh': '10/min',
    'token_verify': '30/min',

    # Accounts - Password Reset
    'password_reset_request': '3/min',
    'password_reset_verify': '5/min',
    'password_reset_confirm': '3/min',

    # Accounts - Password & Phone Change
    'password_change': '3/min',
    'phone_change_request': '3/min',
    'phone_change_verify': '5/min',
}