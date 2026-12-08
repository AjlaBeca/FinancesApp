"""Category artwork: small built-in symbols or normalized, self-contained PNG logos."""
import base64
import binascii
from io import BytesIO
import warnings
from PIL import Image, ImageOps, UnidentifiedImageError

DEFAULT_ICONS = {
    'Food': 'food', 'Groceries': 'cart', 'Restaurants': 'food', 'Takeaway': 'takeaway',
    'Coffee': 'coffee', 'Snacks': 'cookie', 'Home': 'home', 'Rent': 'key',
    'Utilities': 'bolt', 'Household': 'sparkles', 'Furniture': 'sofa',
    'Transport': 'train', 'Public transport': 'train', 'Taxi': 'car',
    'Train': 'train', 'Flights': 'plane', 'Personal': 'person',
    'Clothing': 'shirt', 'Personal care': 'bottle', 'Health': 'medical',
    'Entertainment': 'gamepad', 'Games': 'gamepad', 'Cinema': 'film',
    'Activities': 'ticket', 'Travel': 'globe', 'Accommodation': 'bed',
    'Education': 'graduation', 'University': 'graduation', 'Books': 'book',
    'Courses': 'laptop', 'Other': 'tag',
}
ICONS = set(DEFAULT_ICONS.values()) | {'phone', 'wifi', 'music', 'gift', 'pet', 'heart', 'wallet', 'repeat'}


def normalize_logo(data):
    if data is None:
        return None
    try:
        header, encoded = data.split(',', 1)
        if header not in ('data:image/png;base64', 'data:image/jpeg;base64', 'data:image/webp;base64'):
            raise ValueError('Choose a PNG, JPG, or WebP image.')
        raw = base64.b64decode(encoded, validate=True)
        if len(raw) > 2 * 1024 * 1024:
            raise ValueError('The image must be smaller than 2 MB.')
        with warnings.catch_warnings():
            warnings.simplefilter('error', Image.DecompressionBombWarning)
            with Image.open(BytesIO(raw)) as source:
                if source.format not in ('PNG', 'JPEG', 'WEBP'):
                    raise ValueError('Choose a PNG, JPG, or WebP image.')
                if source.width * source.height > 16_000_000:
                    raise ValueError('Choose an image smaller than 16 megapixels.')
                picture = ImageOps.exif_transpose(source).convert('RGBA')
                picture.thumbnail((256, 256), Image.Resampling.LANCZOS)
                output = BytesIO()
                # Re-encoding drops metadata and any non-image content.
                picture.save(output, format='PNG', optimize=True)
                return 'data:image/png;base64,' + base64.b64encode(output.getvalue()).decode('ascii')
    except (binascii.Error, UnidentifiedImageError, OSError, Image.DecompressionBombWarning, Image.DecompressionBombError) as exc:
        raise ValueError('This image could not be read. Choose a valid PNG, JPG, or WebP logo.') from exc
