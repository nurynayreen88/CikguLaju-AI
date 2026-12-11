"""Bright Minds fast catalogue reads must not open private document payloads."""
from pathlib import Path
from urllib.parse import parse_qs, urlparse
from unittest import TestCase
from unittest.mock import patch
import io
import json
import sys
from types import ModuleType

from web import kp2027_english_y1_v2_private as source

CONF = {"supabase_url": source.HOST, "supabase_key": "not-a-real-secret-" * 3}


class Response(io.BytesIO):
    status = 200


def receipts():
    return [{"part_no": n, "archive_sha256": source.DIGEST}
            for n in range(1, 1 + len(source.PART_BYTES))]


class BrightMindsMenuTests(TestCase):
    def test_exact_pinned_menu_sanity(self):
        data = source._read_catalogue()
        self.assertEqual(len(data), 150)
        self.assertEqual([x["no"] for x in data], list(range(1, 151)))
        self.assertEqual(len({x["unit"] for x in data}), 10)
        self.assertTrue(all(set(x) == {"no", "unit", "tajuk", "sp"} for x in data))

    def test_registry_probe_uses_one_small_read_without_payload(self):
        calls = []

        def read(req, *, timeout):
            calls.append(req.full_url)
            query = parse_qs(urlparse(req.full_url).query)
            self.assertEqual(query["select"], ["part_no,archive_sha256"])
            self.assertEqual(query["archive_sha256"], ["eq." + source.DIGEST])
            self.assertEqual(query["limit"], ["12"])
            return Response(json.dumps(receipts()).encode())

        source._verify_catalogue_parts(CONF["supabase_url"], CONF["supabase_key"], opener=read)
        self.assertEqual(len(calls), 1)

    def test_missing_wrong_duplicate_or_wrongly_ordered_parts_fail_closed(self):
        valid = receipts()
        cases = [valid[:-1], [{**valid[0], "archive_sha256": "wrong"}, *valid[1:]],
                 [valid[0], valid[0], *valid[2:]], [valid[1], valid[0], *valid[2:]]]
        for rows in cases:
            with self.subTest(rows=len(rows)):
                with self.assertRaisesRegex(ValueError, "Incomplete English textbook release"):
                    source._verify_catalogue_parts(
                        CONF["supabase_url"], CONF["supabase_key"],
                        opener=lambda *a, **kw: Response(json.dumps(rows).encode()))

    def test_changed_menu_index_fails_closed_before_registry_query(self):
        source._read_catalogue.cache_clear()
        self.addCleanup(source._read_catalogue.cache_clear)
        with patch.object(Path, "read_bytes", return_value=b"{}"), patch.object(
            source, "_verify_catalogue_parts"
        ) as push:
            with self.assertRaisesRegex(ValueError, "Unpinned"):
                source.catalogue(CONF)
            push.assert_not_called()

    def test_listing_does_not_load_archive(self):
        source._read_catalogue.cache_clear()
        self.addCleanup(source._read_catalogue.cache_clear)
        with patch.object(source, "load_private") as load, patch.object(
            source, "_verify_catalogue_parts"
        ) as read:
            data = source.catalogue(CONF)
            self.assertEqual(len(data), 150)
            read.assert_called_once_with(CONF["supabase_url"], CONF["supabase_key"])
            load.assert_not_called()

    def test_download_still_loads_private_verified_bank(self):
        libraries = {name: ModuleType(name) for name in ("fitz", "web.rpt_word_master_remote")}
        with patch.dict(sys.modules, libraries), patch.object(
            source, "load_private", side_effect=ValueError("archive integrity")
        ) as load:
            with self.assertRaisesRegex(ValueError, "archive integrity"):
                source.render_pair(1, {}, CONF)
            load.assert_called_once_with(CONF["supabase_url"], CONF["supabase_key"])
