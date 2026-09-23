from .models import Restaurant


def create_restaurant(*, owner, **data):
    return Restaurant.objects.create(owner=owner, **data)
