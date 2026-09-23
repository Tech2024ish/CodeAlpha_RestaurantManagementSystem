from .models import MenuCategory, MenuItem


def create_category(**data):
    return MenuCategory.objects.create(**data)


def create_menu_item(**data):
    return MenuItem.objects.create(**data)
