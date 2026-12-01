from django.core.files.storage import FileSystemStorage
from django.utils.deconstruct import deconstructible


@deconstructible
class HeadshotStorage(FileSystemStorage):
    """Local file storage for speaker headshots and talk banners, under MEDIA_ROOT."""
