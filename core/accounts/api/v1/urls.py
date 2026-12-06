from django.urls import path
from . import views

urlpatterns = [
   path('register/',views.RegistrationView.as_view(),name='register'),
   path('verify-otp/', views.VerifyOTPView.as_view(), name='verify-otp'),
]