#!/usr/bin/env python3
"""Convert supported vault images to WebP for the generated site."""

import shutil
import subprocess
from pathlib import Path

from PIL import Image


def convert_image_to_webp(source_path: Path, dest_path: Path) -> None:
    """Write a WebP destination, using the matching encoder for each format."""
    suffix = source_path.suffix.lower()
    if suffix == '.svg':
        subprocess.run(
            ['magick', '-background', 'none', str(source_path), str(dest_path)],
            check=True,
        )
    elif suffix == '.gif':
        subprocess.run(
            ['gif2webp', '-mixed', '-q', '85', '-m', '6', str(source_path), '-o', str(dest_path)],
            check=True,
        )
    elif suffix == '.webp':
        shutil.copy2(source_path, dest_path)
    else:
        with Image.open(source_path) as image:
            if image.mode not in {'RGB', 'RGBA', 'L', 'LA'}:
                mode = 'RGBA' if 'A' in image.getbands() or 'transparency' in image.info else 'RGB'
                image = image.convert(mode)
            image.save(dest_path, format='WEBP', quality=85, method=6)
