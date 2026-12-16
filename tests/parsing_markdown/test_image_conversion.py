import tempfile
import subprocess
import unittest
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
from unittest.mock import patch

from PIL import Image

from scripts.parsing_markdown.image_conversion import convert_image_to_webp


class TestConvertImageToWebp(unittest.TestCase):
    def setUp(self):
        self.tmp_dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp_dir.cleanup)
        self.tmp_path = Path(self.tmp_dir.name)

    def test_svg_uses_inkscape_at_96_dpi_with_transparent_background(self):
        source = self.tmp_path / "diagram.svg"
        dest = self.tmp_path / "diagram.webp"
        source.write_text("<svg/>", encoding="utf-8")

        with (
            patch(
                "scripts.parsing_markdown.image_conversion.subprocess.run",
                return_value=subprocess.CompletedProcess([], 0, stderr=""),
            ) as run,
            patch("scripts.parsing_markdown.image_conversion._save_png_as_webp") as save,
        ):
            convert_image_to_webp(source, dest)

        command = run.call_args.args[0]
        self.assertEqual(command[0:2], ["inkscape", str(source)])
        self.assertEqual(command[2].split("=", 1)[0], "--export-filename")
        self.assertEqual(command[3:], ["--export-dpi=96", "--export-background-opacity=0"])
        self.assertEqual(
            run.call_args.kwargs,
            {"check": True, "capture_output": True, "text": True},
        )
        save.assert_called_once_with(Path(command[2].split("=", 1)[1]), dest)

    def test_svg_filters_known_inkscape_gtk_warnings(self):
        source = self.tmp_path / "diagram.svg"
        dest = self.tmp_path / "diagram.webp"
        source.write_text("<svg/>", encoding="utf-8")
        stderr = (
            "** (inkscape:427): WARNING **: Failed to wrap object of type 'PangoFT2FontMap'.\n"
            "** (inkscape:427): WARNING **: Failed to wrap object of type 'GtkRecentManager'.\n"
            "inkscape: another useful diagnostic\n"
        )
        output = StringIO()

        with (
            patch(
                "scripts.parsing_markdown.image_conversion.subprocess.run",
                return_value=subprocess.CompletedProcess([], 0, stderr=stderr),
            ),
            patch("scripts.parsing_markdown.image_conversion._save_png_as_webp"),
            redirect_stdout(output),
        ):
            convert_image_to_webp(source, dest)

        self.assertEqual(output.getvalue(), "inkscape: another useful diagnostic\n")

    def test_svg_nan_values_are_sanitized_for_inkscape(self):
        source = self.tmp_path / "diagram.svg"
        dest = self.tmp_path / "diagram.webp"
        source.write_text(
            '<svg><metadata>/nan+</metadata><g transform="rotate(0 NaN NaN)"/></svg>',
            encoding="utf-8",
        )

        converted_source_text = []

        def fake_inkscape(command, **_kwargs):
            converted_source_text.append(Path(command[1]).read_text(encoding="utf-8"))
            return subprocess.CompletedProcess(command, 0, stderr="")

        with (
            patch(
                "scripts.parsing_markdown.image_conversion.subprocess.run",
                side_effect=fake_inkscape,
            ) as run,
            patch("scripts.parsing_markdown.image_conversion._save_png_as_webp"),
        ):
            convert_image_to_webp(source, dest)

        command = run.call_args.args[0]
        self.assertEqual(command[0], "inkscape")
        self.assertNotEqual(Path(command[1]), source)
        self.assertEqual(Path(command[1]).name, source.name)
        self.assertEqual(
            converted_source_text,
            [
                '<svg><metadata>/nan+</metadata><g transform="rotate(0 0 0)"/></svg>',
            ],
        )
        self.assertTrue(command[2].startswith("--export-filename="))

    def test_svg_retries_with_cairosvg_when_inkscape_fails(self):
        source = self.tmp_path / "large.svg"
        dest = self.tmp_path / "large.webp"
        source.write_text("<svg/>", encoding="utf-8")

        with (
            patch(
                "scripts.parsing_markdown.image_conversion.subprocess.run",
                side_effect=subprocess.CalledProcessError(1, ["inkscape"]),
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
