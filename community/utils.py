from django.core.exceptions import ValidationError
from django.utils.text import slugify

MAX_IMAGE_BYTES = 5 * 1024 * 1024  # 5 Mo


def unique_slug(model, value, max_length=80, **scope):
    base = slugify(value)[:max_length] or "element"
    slug = base
    counter = 2
    while model.objects.filter(slug=slug, **scope).exists():
        suffix = f"-{counter}"
        slug = f"{base[:max_length - len(suffix)]}{suffix}"
        counter += 1
    return slug


def validate_image_size(image):
    if image and image.size > MAX_IMAGE_BYTES:
        raise ValidationError("Image trop lourde (5 Mo maximum).")
    return image
