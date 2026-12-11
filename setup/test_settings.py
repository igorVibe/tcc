import os

os.environ.setdefault(
    "DJANGO_SECRET_KEY",
    "test-only-not-for-production-key-with-at-least-32-bytes",
)

from .settings import *

DATABASES = {
    'default': {
        'ENGINE': 'django.db.backends.sqlite3',
        'NAME': ':memory:',
    },
}
