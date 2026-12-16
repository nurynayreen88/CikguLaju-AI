import base64
import hashlib
import io
import unittest
from unittest.mock import patch
from zipfile import ZipFile

from web import transisi_schedule_addon as addon


def archive():
    stream = io.BytesIO()
    with ZipFile(stream, "w") as z:
        z.writestr("Original-RPH.docx", b"existing Word content")
        z.writestr("Original-Lembaran.pdf", b"existing PDF content")
    return stream


class TransisiScheduleAddonTest(unittest.TestCase):
    def test_keeps_existing_files_and_adds_exact_pair(self):
        source = archive()
        size = len(source.getvalue())
        docs = {"Kumpulan-A.docx": b"Word A", "Kumpulan-B.docx": b"Word B"}
        with patch.object(addon, "_load", return_value=docs):
            f, actual = addon.append_schedules({"supabase_url": "https://example.invalid", "supabase_key": "test"}, source, size)
        self.assertTrue(source.closed)
        with f, ZipFile(f) as z:
            self.assertEqual(actual, f.seek(0, 2))
            self.assertEqual(z.read("Original-RPH.docx"), b"existing Word content")
            self.assertEqual(z.read("Original-Lembaran.pdf"), b"existing PDF content")
            self.assertEqual({p: z.read(addon.FOLDER + p) for p in docs}, docs)
            self.assertIsNone(z.testzip())

    def test_unavailable_database_keeps_original_untouched(self):
        source = archive()
        exact = source.getvalue()
        with patch.object(addon, "_load", side_effect=OSError):
            f, actual = addon.append_schedules({"supabase_url": "https://example.invalid", "supabase_key": "test"}, source, len(exact))
        self.assertIs(f, source)
        self.assertEqual((actual, f.read()), (len(exact), exact))

    def test_existing_target_path_does_not_overwrite(self):
        source = archive()
        with ZipFile(source, "a") as z:
            z.writestr(addon.FOLDER + "Kumpulan-A.docx", b"existing schedule")
        exact = source.getvalue()
        with patch.object(addon, "_load", return_value={"Kumpulan-A.docx": b"A", "Kumpulan-B.docx": b"B"}):
            f, _ = addon.append_schedules({"supabase_url": "https://example.invalid", "supabase_key": "test"}, source, len(exact))
        self.assertEqual(f.read(), exact)

    def test_pair_is_strict_and_digest_pinned(self):
        data = {"a": b"word-a", "b": b"word-b"}
        pins = {k: (k+".docx", len(v), hashlib.sha256(v).hexdigest()) for k, v in data.items()}
        rows = [{"code": k, "doc_b64": base64.b64encode(v).decode()} for k, v in data.items()]
        with patch.object(addon, "PINS", pins):
            self.assertEqual(addon._validate(rows), {"a.docx": b"word-a", "b.docx": b"word-b"})
            with self.assertRaises(ValueError):
                addon._validate(rows[:1])
            with self.assertRaises(ValueError):
                addon._validate(rows[:1]*2)
            with self.assertRaises(ValueError):
                addon._validate([dict(rows[0], doc_b64=rows[1]["doc_b64"]), rows[1]])
