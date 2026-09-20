from django.core.mail import send_mail


def send_notification(subject: str, message: str, recipients: list[str]) -> int:
    return send_mail(subject, message, None, recipients, fail_silently=False)
