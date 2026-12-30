from django.conf import settings
from django.core.files.storage import FileSystemStorage
from django.utils.deconstruct import deconstructible


@deconstructible
class PrivateStorage(FileSystemStorage):
    """Files with no public URL. Serve them with ``core.views.private_file``."""

    def __init__(self):
        super().__init__(location=settings.PRIVATE_MEDIA_ROOT)

    def url(self, name):
        return ""  # empty, not an error: Django's file widgets read .url on every edit form


private_storage = PrivateStorage()
