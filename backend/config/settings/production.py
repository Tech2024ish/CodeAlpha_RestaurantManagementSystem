from .base import *  # noqa: F403

DEBUG = False
if not SECRET_KEY or SECRET_KEY == "unsafe-development-key-change-me":  # noqa: F405
    raise RuntimeError("DJANGO_SECRET_KEY must be set in production.")
