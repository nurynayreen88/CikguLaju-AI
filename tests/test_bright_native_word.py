from io import BytesIO
from zipfile import ZipFile

import unittest
from unittest.mock import patch

from web import bright_drive_client as bright


def member(n, unit="Unit 01 Synthetic"):
    return (f"03 - RPH Individu Ikut Unit/{unit}/"
            f"CikguLaju_BI_SK_Tahun_1_Bright_Minds_{n:03d}.docx")


def synthetic_word(n):
    out = BytesIO()
    with ZipFile(out, "w") as doc:
        doc.writestr("word/document.xml", f"<document><lesson>{n}</lesson></document>")
    return out.getvalue()


def archive(words, *, omit=None, duplicate=None, replacement=None):
    out = BytesIO()
    with ZipFile(out, "w") as bundle:
        bundle.writestr("01 - Semua 150 RPH English Year 1 Bright Minds.docx", b"not an individual")
        for n, data in words.items():
            if n != omit:
                bundle.writestr(member(n), replacement if replacement is not None and n == 1 else data)
        if duplicate is not None:
            bundle.writestr(member(duplicate, "Unit 02 Duplicate"), words[duplicate])
    return out.getvalue()


class BrightNativeWordTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.words = {n: synthetic_word(n) for n in range(1, 151)}

    def test_every_original_is_returned_byte_for_byte(self):
        with patch.object(bright, "read_archive", return_value=archive(self.words)):
            for n, original in self.words.items():
                with self.subTest(lesson=n):
                    self.assertEqual(bright.read_native_word(n), original)

    def test_rejects_invalid_inventory_or_word(self):
        for kw in (dict(omit=150), dict(duplicate=17), dict(replacement=b"not a DOCX")):
            with self.subTest(scenario=kw):
                with patch.object(bright, "read_archive", return_value=archive(self.words, **kw)):
                    with self.assertRaises(ValueError):
                        bright.read_native_word(1)

    def test_invalid_lesson_does_not_read_storage(self):
        for n in (0, 151, -1, True, "001", 1.0, None):
            with self.subTest(lesson=n):
                with patch.object(bright, "read_archive", side_effect=AssertionError("storage read")):
                    with self.assertRaises(ValueError):
                        bright.read_native_word(n)
