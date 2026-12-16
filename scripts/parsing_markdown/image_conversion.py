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
                _convert_svg_with_inkscape(temporary_source, dest_path)
        else:
            _convert_svg_with_inkscape(source_path, dest_path)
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


def _convert_svg_with_inkscape(source_path: Path, dest_path: Path) -> None:
    try:
        with tempfile.TemporaryDirectory() as temporary_directory:
            temporary_png = Path(temporary_directory) / 'converted.png'
            result = subprocess.run(
                [
                    'inkscape',
                    str(source_path),
                    f'--export-filename={temporary_png}',
                    '--export-dpi=96',
                    '--export-background-opacity=0',
                ],
                check=True,
                capture_output=True,
                text=True,
            )
            _forward_inkscape_stderr(result.stderr)
            _save_png_as_webp(temporary_png, dest_path)
    except subprocess.CalledProcessError as exc:
        _forward_inkscape_stderr(exc.stderr)
        print(f"Inkscape could not render '{source_path}'; retrying with CairoSVG.")
        _convert_svg_with_cairosvg(source_path, dest_path)


def _forward_inkscape_stderr(stderr: str | None) -> None:
    if not stderr:
        return

    visible_lines = [
        line for line in stderr.splitlines()
        if not (
            "WARNING" in line
            and "Failed to wrap object of type" in line
            and ("PangoFT2FontMap" in line or "GtkRecentManager" in line)
        )
    ]
    if visible_lines:
        print("\n".join(visible_lines))


def _save_png_as_webp(png_path: Path, dest_path: Path) -> None:
    with Image.open(png_path) as image:
        image.save(dest_path, format='WEBP', quality=85, method=6)


def _convert_svg_with_cairosvg(source_path: Path, dest_path: Path) -> None:
    with tempfile.TemporaryDirectory() as temporary_directory:
        temporary_png = Path(temporary_directory) / 'converted.png'
        cairosvg.svg2png(url=str(source_path), write_to=str(temporary_png))
        _save_png_as_webp(temporary_png, dest_path)
