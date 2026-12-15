#!/usr/bin/env python3
"""Convert supported vault images to WebP for the generated site."""

import shutil
import re
import subprocess
import tempfile
from pathlib import Path

import cairosvg
from PIL import Image


def convert_image_to_webp(source_path: Path, dest_path: Path) -> None:
    """Write a WebP destination, using the matching encoder for each format."""
    suffix = source_path.suffix.lower()
    if suffix == '.svg':
        svg_content = source_path.read_text(encoding='utf-8')
        sanitized_svg, replacements = re.subn(
            r'(rotate\(\s*[-+]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][-+]?\d+)?\s+)nan(\s+)nan(\s*\))',
            r'\g<1>0\g<2>0\g<3>',
            svg_content,
            flags=re.IGNORECASE,
        )
        if replacements:
            with tempfile.TemporaryDirectory() as temporary_directory:
                temporary_source = Path(temporary_directory) / source_path.name
                temporary_source.write_text(sanitized_svg, encoding='utf-8')
                _convert_svg_with_magick(temporary_source, dest_path)
        else:
            _convert_svg_with_magick(source_path, dest_path)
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


def _convert_svg_with_magick(source_path: Path, dest_path: Path) -> None:
    try:
        subprocess.run(
            [
                'magick',
                '-font', 'DejaVu-Sans',
                '-background', 'none',
                str(source_path),
                str(dest_path),
            ],
            check=True,
        )
    except subprocess.CalledProcessError:
        print(f"ImageMagick could not render '{source_path}'; retrying with CairoSVG.")
        _convert_svg_with_cairosvg(source_path, dest_path)


def _convert_svg_with_cairosvg(source_path: Path, dest_path: Path) -> None:
    with tempfile.TemporaryDirectory() as temporary_directory:
        temporary_png = Path(temporary_directory) / 'converted.png'
        cairosvg.svg2png(url=str(source_path), write_to=str(temporary_png))
        with Image.open(temporary_png) as image:
            image.save(dest_path, format='WEBP', quality=85, method=6)
