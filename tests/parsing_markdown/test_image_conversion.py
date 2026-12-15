import tempfile
import subprocess
import unittest
from pathlib import Path
from unittest.mock import patch

from PIL import Image

from scripts.parsing_markdown.image_conversion import convert_image_to_webp


class TestConvertImageToWebp(unittest.TestCase):
    def setUp(self):
        self.tmp_dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp_dir.cleanup)
        self.tmp_path = Path(self.tmp_dir.name)

    def test_svg_uses_requested_magick_command(self):
        source = self.tmp_path / "diagram.svg"
        dest = self.tmp_path / "diagram.webp"
        source.write_text("<svg/>", encoding="utf-8")

        with patch("scripts.parsing_markdown.image_conversion.subprocess.run") as run:
            convert_image_to_webp(source, dest)

        run.assert_called_once_with(
            ["magick", "-font", "DejaVu-Sans", "-background", "none", str(source), str(dest)],
            check=True,
        )

    def test_svg_nan_values_are_sanitized_for_magick(self):
        source = self.tmp_path / "diagram.svg"
        dest = self.tmp_path / "diagram.webp"
        source.write_text(
            '<svg><metadata>/nan+</metadata><g transform="rotate(0 NaN NaN)"/></svg>',
            encoding="utf-8",
        )

        converted_source_text = []

        def fake_magick(command, check):
            converted_source_text.append(Path(command[5]).read_text(encoding="utf-8"))

        with patch(
            "scripts.parsing_markdown.image_conversion.subprocess.run",
            side_effect=fake_magick,
        ) as run:
            convert_image_to_webp(source, dest)

        command = run.call_args.args[0]
        self.assertEqual(command[0:5], ["magick", "-font", "DejaVu-Sans", "-background", "none"])
        self.assertNotEqual(Path(command[5]), source)
        self.assertEqual(Path(command[5]).name, source.name)
        self.assertEqual(
            converted_source_text,
            [
                '<svg><metadata>/nan+</metadata><g transform="rotate(0 0 0)"/></svg>',
            ],
        )
        self.assertEqual(command[6], str(dest))

    def test_svg_retries_with_cairosvg_when_magick_fails(self):
        source = self.tmp_path / "large.svg"
        dest = self.tmp_path / "large.webp"
        source.write_text("<svg/>", encoding="utf-8")

        with (
            patch(
                "scripts.parsing_markdown.image_conversion.subprocess.run",
                side_effect=subprocess.CalledProcessError(1, ["magick"]),
            ),
            patch(
                "scripts.parsing_markdown.image_conversion._convert_svg_with_cairosvg"
            ) as fallback,
        ):
            convert_image_to_webp(source, dest)

        fallback.assert_called_once_with(source, dest)

    def test_gif_uses_requested_gif2webp_command(self):
        source = self.tmp_path / "animation.gif"
        dest = self.tmp_path / "animation.webp"
        source.write_bytes(b"gif")

        with patch("scripts.parsing_markdown.image_conversion.subprocess.run") as run:
            convert_image_to_webp(source, dest)

        run.assert_called_once_with(
            ["gif2webp", "-mixed", "-q", "85", "-m", "6", str(source), "-o", str(dest)],
            check=True,
        )

    def test_png_is_converted_using_pillow(self):
        source = self.tmp_path / "picture.png"
        dest = self.tmp_path / "picture.webp"
        Image.new("RGB", (2, 2), "red").save(source)

        convert_image_to_webp(source, dest)

        with Image.open(dest) as result:
            self.assertEqual(result.format, "WEBP")
            self.assertEqual(result.size, (2, 2))

    def test_existing_webp_is_copied_without_reencoding(self):
        source = self.tmp_path / "picture.webp"
        dest = self.tmp_path / "copy.webp"
        source.write_bytes(b"already-webp")

        convert_image_to_webp(source, dest)

        self.assertEqual(dest.read_bytes(), b"already-webp")


if __name__ == "__main__":
    unittest.main()
