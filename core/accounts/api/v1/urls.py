from django.urls import path
from . import views

urlpatterns = [
   # register
   path('register/', views.RegistrationView.as_view(), name='register'),
   path('verify-otp/', views.VerifyOTPView.as_view(), name='verify-otp'),
   path('resend-otp/', views.ResendOTPView.as_view(), name='resend-otp'),

   # login
   path('token/', views.LoginApiView.as_view(), name='login'),
]