from rest_framework import serializers
from accounts.models import User, phone_validator
from django.contrib.auth.password_validation import validate_password
from rest_framework_simplejwt.serializers import TokenObtainPairSerializer
from django.core.validators import RegexValidator

otp_validator = RegexValidator(
    regex=r'^[0-9]{6}$',
    message='OTP must contain exactly 6 digits.'
)

class RegistrationSerializer(serializers.ModelSerializer):
    password = serializers.CharField(write_only=True, min_length=8)
    confirm_password = serializers.CharField(write_only=True, min_length=8)

    class Meta:
        model = User
        fields = ['phone', 'password', 'confirm_password']

    def validate(self, attrs):
        password = attrs.get('password')
        confirm_password = attrs.pop('confirm_password')

        if password != confirm_password:
            raise serializers.ValidationError({
                "confirm_password": "Passwords do not match."
            })
        user = User(phone=attrs['phone'])
        validate_password(password, user=user)

        return attrs
        
    def create(self, validated_data):
        return User.objects.create_user(**validated_data)
    
class VerifyOTPSerializer(serializers.Serializer):
    phone = serializers.CharField(max_length=11, validators=[phone_validator])
    otp_code = serializers.CharField(max_length=6, validators=[otp_validator])

class ResendOTPSerializer(serializers.Serializer):
    phone = serializers.CharField(max_length=11, validators=[phone_validator])

class LoginSerializer(TokenObtainPairSerializer):
    
    @classmethod
    def get_token(cls, user):
        token = super().get_token(user)

        token['user_id'] = user.id
        token['phone'] = user.phone
        token['role'] = user.role

        return token
    
class PasswordResetRequestSerializer(serializers.Serializer):
    phone = serializers.CharField(
        max_length=11,
        validators=[phone_validator]
    )

class PasswordResetVerifySerializer(serializers.Serializer):
    phone = serializers.CharField(
        max_length=11,
        validators=[phone_validator]
    )
    otp_code = serializers.CharField(
        max_length=6,
        min_length=6,
        validators=[otp_validator]
    )

class PasswordResetConfirmSerializer(serializers.Serializer):
    phone = serializers.CharField(
        max_length=11,
        validators=[phone_validator]
    )
    otp_code = serializers.CharField(
        max_length=6,
        min_length=6,
        validators=[otp_validator]
    )
    password = serializers.CharField(
        write_only=True,
        min_length=8
    )
    confirm_password = serializers.CharField(
        write_only=True,
        min_length=8
    )

    def validate(self, attrs):
        password = attrs.get('password')
        confirm_password = attrs.pop('confirm_password')

        if password != confirm_password:
            raise serializers.ValidationError({
                "confirm_password": "Passwords do not match."
            })
        
        user = User.objects.filter(
            phone=attrs['phone'],
            is_active=True
        ).first()

        if user:
            validate_password(password, user=user)

        return attrs
    
class PasswordChangeSerializer(serializers.Serializer):
    old_password = serializers.CharField(write_only=True)
    new_password = serializers.CharField(
        write_only=True,
        min_length=8
    )
    confirm_new_password = serializers.CharField(
        write_only=True,
        min_length=8
    )

    def validate(self, attrs):
        new_password = attrs.get('new_password')
        confirm_new_password = attrs.pop('confirm_new_password')

        if new_password != confirm_new_password:
            raise serializers.ValidationError({
                'confirm_new_password': 'Passwords do not match.'
            })

        user = self.context['request'].user
        validate_password(attrs['new_password'], user=user)

        return attrs
    
class PhoneChangeRequestSerializer(serializers.Serializer):

    new_phone = serializers.CharField(
        max_length=11,
        validators=[phone_validator]
    )

class PhoneChangeVerifySerializer(serializers.Serializer):

    new_phone = serializers.CharField(
        max_length=11,
        validators=[phone_validator]
    )

    otp_code = serializers.CharField(
        min_length=6,
        max_length=6,
        validators=[otp_validator]
    )