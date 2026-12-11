from django.conf import settings
from django.core.files.storage import FileSystemStorage
from django.utils.deconstruct import deconstructible

if settings.S3_BUCKET:
    from storages.backends.s3 import S3Storage as StorageBase
else:
    StorageBase = FileSystemStorage


@deconstructible
class HeadshotStorage(StorageBase):
    """Storage for speaker headshots and talk banners: S3 when configured, else MEDIA_ROOT."""
