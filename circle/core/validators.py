from django.core.exceptions import ValidationError
from PIL import Image, UnidentifiedImageError

MAX_IMAGE_SIZE = 5 * 1024 * 1024  # 5 MB
ALLOWED_IMAGE_FORMATS = {'JPEG', 'PNG', 'GIF', 'WEBP'}


def validate_image_upload(file):
    """Check uploaded image size and real image format."""
    if getattr(file, 'size', 0) > MAX_IMAGE_SIZE:
        raise ValidationError('Image file must be 5 MB or smaller.')

    try:
        file.seek(0)
        image = Image.open(file)
        image_format = image.format
        image.verify()
    except (UnidentifiedImageError, OSError, ValueError, Image.DecompressionBombError):
        raise ValidationError('Upload a valid image file.')
    finally:
        file.seek(0)

    if image_format not in ALLOWED_IMAGE_FORMATS:
        raise ValidationError('Image type must be JPEG, PNG, GIF, or WEBP.')
