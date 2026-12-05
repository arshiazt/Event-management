from celery import shared_task

@shared_task
def send_otp(phone, otp_code):
    print(f"Sending OTP {otp_code} to {phone}")
    return True