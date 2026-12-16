import tempfile
import unittest
from pathlib import Path
from textwrap import dedent
from unittest.mock import patch

from scripts.obsidian_to_jekyll import (
    ObsidianToJekyllConverter,
    MANIFEST_FILENAME,
)


class TestRunEndToEnd(unittest.TestCase):
    """No test previously drove run() itself end-to-end — every other test
    exercises the converter's sub-methods directly. This covers the full
    pipeline against a small fake vault: copying, image collection,
    frontmatter injection, wikilink/image conversion, and manifest writing,
    all wired together the way the real entrypoint invokes them."""

    def setUp(self):
        self.tmp_dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp_dir.cleanup)
        self.tmp_path = Path(self.tmp_dir.name)
        self.vault = self.tmp_path / "vault"
        self.output = self.tmp_path / "output"
        self.source = self.tmp_path / "source"
        self.vault.mkdir()
        self.source.mkdir()
        # output dir intentionally NOT pre-created — run() should create it

    def run_converter(self, converter):
        def fake_conversion(source, dest):
            dest.write_bytes(b"webp")

        with patch("scripts.obsidian_to_jekyll.convert_image_to_webp", side_effect=fake_conversion):
            converter.run()

    def test_run_produces_expected_output_tree(self):
        about_dir = self.vault / "about"
        about_dir.mkdir()
        (about_dir / "about.md").write_text("About me\n\n![Photo](photo.png)", encoding="utf-8")
        (self.vault / "photo.png").write_bytes(b"fake-bytes")
        posts_dir = self.vault / "posts"
        posts_dir.mkdir()
        (posts_dir / "hello.md").write_text("# Hello\n\n[[about]]", encoding="utf-8")
        (self.source / "CNAME").write_text("example.com", encoding="utf-8")

        converter = ObsidianToJekyllConverter(self.vault, self.output, self.source)
        self.run_converter(converter)

        about = (self.output / "about" / "about.md").read_text(encoding="utf-8")
        self.assertIn("permalink: /about/", about)
        self.assertIn("{% include figure.html", about)
        # photo.png sits at the vault root (no parent dir), so it lands
        # directly under assets/ with no bucket, and the resolved src
        # reflects that.
        self.assertIn('src="assets/photo.webp"', about)

        hello = (self.output / "_posts" / "hello.md").read_text(encoding="utf-8")
        self.assertIn("{% link about/about.md %}", hello)

        self.assertTrue((self.output / "assets" / "photo.webp").exists())
        self.assertTrue((self.output / "CNAME").exists())
        self.assertTrue((self.output / MANIFEST_FILENAME).exists())

    def test_second_run_with_no_changes_touches_nothing_new(self):
        about_dir = self.vault / "about"
        about_dir.mkdir()
        (about_dir / "about.md").write_text("About me", encoding="utf-8")

        first_converter = ObsidianToJekyllConverter(self.vault, self.output, self.source)
        self.run_converter(first_converter)
        first_output = (self.output / "about" / "about.md").read_text(encoding="utf-8")

        second_converter = ObsidianToJekyllConverter(self.vault, self.output, self.source)
        self.run_converter(second_converter)
        second_output = (self.output / "about" / "about.md").read_text(encoding="utf-8")

        self.assertEqual(first_output, second_output)

    def test_excalidraw_note_ends_up_as_a_working_image_include(self):
        whiteboard_dir = self.vault / "journey" / "whiteboard"
        whiteboard_dir.mkdir(parents=True)
        (whiteboard_dir / "website-whiteboard.excalidraw.md").write_text(
            '{"type":"excalidraw","elements":[]}', encoding="utf-8"
        )
        #!important SVG is expected to exist due to Obsidian settings "Auto export svg" setting - simulate
        (whiteboard_dir / "website-whiteboard.excalidraw.svg").write_text(
            "<svg></svg>", encoding="utf-8"
        )

        converter = ObsidianToJekyllConverter(self.vault, self.output, self.source)
        self.run_converter(converter)

        note = (self.output / "journey" / "whiteboard" / "website-whiteboard.excalidraw.md").read_text(encoding="utf-8")
        self.assertNotIn('"type":"excalidraw"', note)
        self.assertIn("{% include figure.html", note)
        # The SVG lives under vault/journey/whiteboard/, so it's bucketed
        # into assets/journey/, and the resolved src reflects that bucket.
        self.assertIn('src="assets/journey/website-whiteboard.excalidraw-from-svg.webp"', note)
        self.assertIn("layout: section", note)

        self.assertTrue(
            (self.output / "assets" / "journey" / "website-whiteboard.excalidraw-from-svg.webp").exists()
        )

    def test_replacing_excalidraw_note_does_not_create_svg(self):
        whiteboard_dir = self.vault / "journey" / "whiteboard"
        whiteboard_dir.mkdir(parents=True)
        (whiteboard_dir / "website-whiteboard.excalidraw.md").write_text(
            '{"type":"excalidraw","elements":[]}', encoding="utf-8"
        )

        converter = ObsidianToJekyllConverter(self.vault, self.output, self.source)
        self.run_converter(converter)

        note = (self.output / "journey" / "whiteboard" / "website-whiteboard.excalidraw.md").read_text(encoding="utf-8")
        self.assertNotIn('"type":"excalidraw"', note)
        self.assertIn("{% include figure.html", note)
        self.assertIn('src="website-whiteboard.excalidraw.svg"', note)
        self.assertIn("layout: section", note)

        self.assertFalse(
            (self.output / "assets" / "journey" / "website-whiteboard.excalidraw.svg").exists()
        )

    def test_image_in_non_posts_folder_is_not_duplicated(self):
        # Regression test: images used to be copied twice for any vault
        # folder other than posts/ — once verbatim by copy_vault_resources,
        # once bucketed into assets/ by copy_vault_images_into_assets_directory.
        buttons_dir = self.vault / "88x31" / "memes-as-buttons"
        buttons_dir.mkdir(parents=True)
        (buttons_dir / "free-real-estate.svg").write_text("<svg></svg>", encoding="utf-8")

        converter = ObsidianToJekyllConverter(self.vault, self.output, self.source)
        self.run_converter(converter)

        self.assertTrue(
            (self.output / "assets" / "88x31" / "free-real-estate-from-svg.webp").exists()
        )
        self.assertFalse(
            (self.output / "88x31" / "memes-as-buttons" / "free-real-estate.svg").exists()
        )
        self.assertFalse((self.output / "88x31").exists())

    def test_missing_vault_does_not_raise_and_produces_no_output(self):
        missing_vault = self.tmp_path / "does-not-exist"
        converter = ObsidianToJekyllConverter(missing_vault, self.output, self.source)

        converter.run()  # should print a message and return, not raise

        self.assertFalse(self.output.exists())

    def test_malformed_jekyll_data_yaml_fails_with_file_name(self):
        data_dir = self.vault / "data"
        data_dir.mkdir()
        (data_dir / "guestbook.yml").write_text(
            "- id: '123'\n  status: approved\n - id: '456'\n",
            encoding="utf-8",
        )

        converter = ObsidianToJekyllConverter(self.vault, self.output, self.source)

        with self.assertRaisesRegex(RuntimeError, r"Invalid Jekyll data YAML.*guestbook\.yml"):
            converter.run()

    def test_data_folder_is_renamed_to_underscore_data(self):
        # Jekyll only reads data collections from _data/ — same underscore
        # rename as posts/ -> _posts/, filenames left as-is (not slugified).
        data_dir = self.vault / "data"
        data_dir.mkdir()
        (data_dir / "image_popups.yml").write_text(
            "image_popups: []\n", encoding="utf-8"
        )

        converter = ObsidianToJekyllConverter(self.vault, self.output, self.source)
        self.run_converter(converter)

        self.assertTrue((self.output / "_data" / "image_popups.yml").exists())
        self.assertFalse((self.output / "data").exists())

    def test_image_popup_entry_from_vault_data_reaches_the_rendered_include(self):
        buttons_dir = self.vault / "assets" / "88x31" / "buttons-memes"
        buttons_dir.mkdir(parents=True)
        (buttons_dir / "free-real-estate.gif").write_bytes(b"fake-gif-bytes")

        data_dir = self.vault / "data"
        data_dir.mkdir()
        (data_dir / "image_popups.yml").write_text(dedent("""\
            image_popups:
              - image_vault: "assets/88x31/buttons-memes/free-real-estate.gif"
                image_source: "https://knowyourmeme.com/memes/free-real-estate"
                popup_blurb: "A classic meme"
            """), encoding="utf-8")

        about_dir = self.vault / "about"
        about_dir.mkdir()
        (about_dir / "about.md").write_text(
            "cloning the repo is ![[free-real-estate.gif]] basically free real estate",
            encoding="utf-8",
        )

        converter = ObsidianToJekyllConverter(self.vault, self.output, self.source)
        self.run_converter(converter)

        about = (self.output / "about" / "about.md").read_text(encoding="utf-8")
        self.assertIn('popup_src="https://knowyourmeme.com/memes/free-real-estate"', about)
        self.assertIn('popup_blurb="A classic meme"', about)

    def test_image_popup_preview_from_vault_data_reaches_the_rendered_include(self):
        buttons_dir = self.vault / "assets" / "88x31" / "buttons-memes"
        buttons_dir.mkdir(parents=True)
        (buttons_dir / "free-real-estate.gif").write_bytes(b"fake-gif-bytes")

        data_dir = self.vault / "data"
        data_dir.mkdir()
        (data_dir / "image_popups.yml").write_text(dedent("""\
            image_popups:
              - image_vault: "assets/88x31/buttons-memes/free-real-estate.gif"
                image_source: "https://knowyourmeme.com/memes/free-real-estate"
                image_preview: "https://example.com/original.jpg"
                popup_blurb: "A classic meme"
            """), encoding="utf-8")

        about_dir = self.vault / "about"
        about_dir.mkdir()
        (about_dir / "about.md").write_text(
            "cloning the repo is ![[free-real-estate.gif]] basically free real estate",
            encoding="utf-8",
        )

        converter = ObsidianToJekyllConverter(self.vault, self.output, self.source)
        self.run_converter(converter)

        about = (self.output / "about" / "about.md").read_text(encoding="utf-8")
        self.assertIn('popup_preview="https://example.com/original.jpg"', about)

    def test_image_popup_preview_defaults_to_displayed_image_end_to_end(self):
        buttons_dir = self.vault / "assets" / "88x31" / "buttons-memes"
        buttons_dir.mkdir(parents=True)
        (buttons_dir / "calculating-puzzled.gif").write_bytes(b"fake-gif-bytes")

        about_dir = self.vault / "about"
        about_dir.mkdir()
        (about_dir / "about.md").write_text(
            "not sure what to think ![[calculating-puzzled.gif]] about this",
            encoding="utf-8",
        )

        converter = ObsidianToJekyllConverter(self.vault, self.output, self.source)
        self.run_converter(converter)

        about = (self.output / "about" / "about.md").read_text(encoding="utf-8")
        self.assertIn('popup_preview="assets/88x31/calculating-puzzled-from-gif.webp"', about)

    def test_inline_image_with_no_popup_entry_falls_back_end_to_end(self):
        buttons_dir = self.vault / "assets" / "88x31" / "buttons-memes"
        buttons_dir.mkdir(parents=True)
        (buttons_dir / "calculating-puzzled.gif").write_bytes(b"fake-gif-bytes")

        about_dir = self.vault / "about"
        about_dir.mkdir()
        (about_dir / "about.md").write_text(
            "not sure what to think ![[calculating-puzzled.gif]] about this",
            encoding="utf-8",
        )

        # No data/image_popups.yml at all in this vault run.
        converter = ObsidianToJekyllConverter(self.vault, self.output, self.source)
        self.run_converter(converter)

        about = (self.output / "about" / "about.md").read_text(encoding="utf-8")
        self.assertIn('popup_src="assets/88x31/calculating-puzzled-from-gif.webp"', about)
        self.assertIn('popup_blurb="No details yet"', about)


if __name__ == '__main__':
    unittest.main()
