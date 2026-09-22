from .models import User


def get_user_by_email(*, email):
    return User.objects.filter(email=User.objects.normalize_email(email).lower()).first()
