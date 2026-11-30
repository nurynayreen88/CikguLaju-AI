"""Internal QA reader, not a production download endpoint."""
from hashlib import sha256
from io import BytesIO
import json
from zipfile import ZipFile
from .kp2027_year1_rpt_four_subject_registry import SUBJECTS

QA_SHA = "9ab82af070bc4535667eec2b318301ae1f48712b323e775c038ad2c2183be9a6"

def read_qa_bundle(data: bytes):
    if len(data) != 628477 or sha256(data).hexdigest() != QA_SHA:
        raise ValueError("QA bundle checksum mismatch")
    expected = {
        f"RPT_KP2027_T1_{subject}_AB_GABUNGAN_SEMAKAN.{fmt}": (subject, fmt)
        for subject in SUBJECTS for fmt in ("docx", "pdf")
    }
    with ZipFile(BytesIO(data)) as z:
        names = z.namelist()
        if len(names) != 9 or set(names) != set(expected) | {"MANIFEST_QA.json"}:
            raise ValueError("Unexpected archive members")
        m = json.loads(z.read("MANIFEST_QA.json"))
        if m["status"] != "HOLD" or set(m["subjects"]) != set(SUBJECTS):
            raise ValueError("Unexpected QA status or subject")
        entries = {e["name"]: e for e in m["files"]}
        if len(m["files"]) != 8 or set(entries) != set(expected):
            raise ValueError("Unexpected manifest members")
        for s, (a, b) in SUBJECTS.items():
            q = m["subjects"][s]
            if q["counts"] != {"A": a, "B": b} or q["source_sp_sequence_identical"] != {"A": True, "B": True} or q["blank_pages"] or q["missing_table_headers"]:
                raise ValueError("Structure QA failed")
        out = {}
        for name, (subject, fmt) in expected.items():
            payload = z.read(name)
            e = entries[name]
            signature = b"%PDF-" if fmt == "pdf" else b"PK\x03\x04"
            if not payload.startswith(signature) or len(payload) != e["bytes"] or sha256(payload).hexdigest() != e["sha256"]:
                raise ValueError("Invalid document: " + name)
            out[(subject, fmt)] = (payload, name, e["sha256"])
        return out
