from django.urls import path
from . import views
from rest_framework_simplejwt.views import TokenVerifyView, TokenRefreshView

urlpatterns = [
   # register
   path('register/', views.RegistrationView.as_view(), name='register'),

   # otp code
   path('verify-otp/', views.VerifyOTPView.as_view(), name='verify-otp'),
   path('resend-otp/', views.ResendOTPView.as_view(), name='resend-otp'),

   # login
   path('token/', views.LoginApiView.as_view(), name='login'),
   path('token/refresh/', TokenRefreshView.as_view(), name='token_refresh'),
   path('token/verify/', TokenVerifyView.as_view(), name='token_verify'),

   # logout
   path('logout/', views.LogoutView.as_view(), name='logout'),

   # reset password
   path('password/reset/', views.PasswordResetRequestView.as_view(), name='password_reset'),
   path('password/reset/verify/', views.PasswordResetVerifyView.as_view(), name='password_reset_verify'),
   path('password/reset/confirm/', views.PasswordResetConfirmView.as_view(), name='password_reset_confirm'),

   # change password
   path('password/change/', views.PasswordChangeView.as_view(), name='password_change'),

   # change phone
   path('phone/change/', views.PhoneChangeRequestView.as_view(), name='phone_change_request'),
   path('phone/change/verify/', views.PhoneChangeVerifyView.as_view(), name='phone_change_verify'),
]