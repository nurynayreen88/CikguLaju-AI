"""Offline 5P candidate QA only; no user route or READY flag."""
import hashlib
import io
import json
import re
import unittest
from pathlib import Path

from docx import Document
from web.psv_2027_rph_release_bridge import load_candidate
from web.rph_5p_v5_layout import PHASE_KEYS, Palette, render_word

ROOT = Path(__file__).resolve().parents[1]
BANK = ROOT / "audits/psv_sk_5p_y2_batch01_20261129.json"
BANKS = (BANK, ROOT / "audits/psv_sk_5p_y3_20261129.json", ROOT / "audits/psv_sk_5p_y4_001_020_20261129.json", ROOT / "audits/psv_sk_5p_y5_20261129.json", ROOT / "audits/psv_sk_5p_y6_20261129.json")
PALETTE = Palette("F0E0CD", "F8F0E8", "F8F0E8", "BBA38A")


def candidate(record):
    raw = (ROOT / record["source_path"]).read_bytes()
    blob = hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()
    if blob != record["git_blob_sha"] or record["ready"] is not False:
        raise ValueError("Source changed or unauthorized release")
    year, pdp = record["year"], record["pdp"]
    plan = load_candidate(year, pdp, preview=True)
    if plan is None:
        raise ValueError("Missing ordinary source")
    # Remove only internal printed identifiers; source remains unchanged.
    materials = re.sub(r"\s+PdP\s*\d+\b", "", plan["materials"], flags=re.I)
    source = {
        "subject": "psv_sk", "year": year, "lesson_id": f"PSV-{year}-{pdp:03d}",
        "curriculum": "KSSR", "topic": plan["title"],
        "sk": plan["standard_descriptions"]["sk"],
        "sp": plan["standard_descriptions"]["sp"].replace(" · ", "\n"),
        "objective": plan["objective"], "criteria": plan["evidence"],
        "closure": re.sub(r"\bPdP\s*\d+\b", "sesi seterusnya", plan["stages"]["penutup"], flags=re.I),
        "aids_pak21_emk": materials + " / " + record["support_proposal"],
        "remedial_enrichment": plan["differentiation"] + " Keselamatan: " + plan["safety"],
        "reflection": "",
    }
    normalized = json.dumps(source, ensure_ascii=False, sort_keys=True).encode()
    companion = {k: source[k] for k in ("subject", "year", "lesson_id", "curriculum")}
    companion.update(source_sha256=hashlib.sha256(normalized).hexdigest(), phases=record["phases"])
    return source, companion, normalized


class PSV5PBatch01(unittest.TestCase):
    def test_all_210_individual_draft_word_layouts(self):
        for year, bank_path in zip((2, 3, 4, 5, 6), BANKS):
            with self.subTest(year=year):
                self.check_bank(year, bank_path)

    def check_bank(self, year, bank_path):
        bank = json.loads(bank_path.read_text(encoding="utf-8"))
        self.assertEqual(bank["status"], "QA_HOLD")
        self.assertEqual([r["pdp"] for r in bank["records"]], list(range(1, 43)))
        unique = set()
        for record in bank["records"]:
            with self.subTest(pdp=record["pdp"]):
                self.assertEqual(record["year"], year)
                source, companion, raw = candidate(record)
                self.assertEqual(set(companion["phases"]), set(PHASE_KEYS))
                for phase in companion["phases"].values():
                    self.assertNotIn(phase, unique)
                    unique.add(phase)
                word = render_word(source, companion, source_bytes=raw,
                                   palette=PALETTE, subject_heading=f"PENDIDIKAN SENI VISUAL SK\nTAHUN {year}")
                doc = Document(io.BytesIO(word))
                self.assertEqual(len(doc.tables), 1)
                table = doc.tables[0]
                self.assertEqual(len(table.rows), 21)
                self.assertEqual(table.cell(3, 1).text, source["sk"])
                self.assertEqual(table.cell(4, 1).text, source["sp"])
                self.assertEqual(table.cell(5, 1).text, source["objective"])
                self.assertEqual(table.cell(6, 1).text, source["criteria"])
                for i, key in enumerate(PHASE_KEYS):
                    self.assertEqual(table.cell(8+2*i, 1).text, companion["phases"][key])
                self.assertEqual(table.cell(17, 1).text, source["closure"])
                self.assertEqual(table.cell(20, 0).text, "Refleksi")
                self.assertFalse(table.cell(20, 1).text.strip())
                self.assertIsNone(load_candidate(year, record["pdp"]))
                text = "\n".join(c.text for row in table.rows for c in row.cells)
                self.assertIsNone(re.search(r"\b(?:PdP|Lesson)\s*\d+\b|\bKumpulan\s+[AB]\b", text, re.I))


if __name__ == "__main__":
    unittest.main()
