from unittest import TestCase

from private_drive_assets import Unavailable
from private_drive_unit_registry import UNIT_PINS, load_unit_registry, resolve_unit_blob

MATH2 = ("kssr", "2", "MATH")
ID = "exampleOnly793"
NAME = "CikguLaju_RPH_Matematik_SK_Tahun_2_KSSR_Word.zip"
SIZE = 4114397
DIGEST = "ff940a3b4aedb1e0107aa8a6ac5dde4ecd817e7a59b9705fe99a0ff75ea6e7f5"


class RegistryTest(TestCase):
    def test_explicit_opt_in_for_exact_edition_only(self):
        self.assertEqual(len(UNIT_PINS), 21)
        empty = load_unit_registry([])
        self.assertIsNone(resolve_unit_blob(empty, MATH2, "tahun-unit", NAME, SIZE, DIGEST))
        registry = load_unit_registry([(MATH2, ID)])
        self.assertIsNone(resolve_unit_blob(registry, MATH2, "asal", NAME, SIZE, DIGEST))
        self.assertIsNone(resolve_unit_blob(registry, ("kssr", "3", "MATH"),
                                            "tahun-unit", NAME, SIZE, DIGEST))
        b = resolve_unit_blob(registry, MATH2, "tahun-unit", NAME, SIZE, DIGEST)
        self.assertEqual((b.file_id, b.size, b.digest, b.filename), (ID, SIZE, DIGEST, NAME))

    def test_unexpected_configuration_refused(self):
        for records in ([(MATH2, ID), (MATH2, "anotherTestID")],
                        [(MATH2, ID), (("kssr", "3", "MATH"), ID)],
                        [(("kssr", "1", "MATH"), ID)],
                        [(MATH2, "https://example.test/123")]):
            with self.subTest(records=records), self.assertRaises(ValueError):
                load_unit_registry(records)

    def test_catalogue_drift_or_invalid_name_fails_closed(self):
        registry = load_unit_registry([(MATH2, ID)])
        for name, s, d in ((NAME, SIZE, "0"*64), (NAME, SIZE+1, DIGEST),
                           ("unsafe/name.zip", SIZE, DIGEST)):
            with self.subTest(name=name,size=s), self.assertRaisesRegex(Unavailable, "^Bahan belum tersedia$"):
                resolve_unit_blob(registry, MATH2, "tahun-unit", name, s, d)
