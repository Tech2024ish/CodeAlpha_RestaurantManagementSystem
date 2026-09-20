from django.core.files.base import File
from django.core.files.storage import default_storage


def save_file(name: str, content: File) -> str:
    return default_storage.save(name, content)
