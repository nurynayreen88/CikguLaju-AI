import copy
import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from zipfile import ZipFile
from tools.import_materials_zip import unpack
from tools.publish_materials_universal import publish
from web.universal_material_catalog import empty, activate, rollback, set_visibility, visible_subjects, is_visible
from web.universal_material_catalog_store import CatalogConflict

M="kssr/sk/2/matematik/MT2-PDP-001/rph/"
S="kssr/sk/2/sains/SC2-PDP-001/rph/"
D="dpk_edisi_3/sk/2/matematik/MT2-PDP-001/rph/"

def item(key, raw, prev=None):
    return dict(key=key, sha256=hashlib.sha256(raw).hexdigest(), size=len(raw),
                approved=True, storage_verified=True, expected_active_sha256=prev,
                release_id="release-test")

class Storage:
    def stage(self,key,raw,mime):
        if raw == b"FAIL":
            raise ValueError("Synthetic failure")
        return "staged"

class Store:
    def __init__(self, catalog=None):
        self.catalog=copy.deepcopy(catalog or empty())
    def load(self):
        return copy.deepcopy(self.catalog)
    def save(self, catalog, expected_revision):
        if self.catalog["revision"] != expected_revision:
            raise CatalogConflict("revision")
        self.catalog=copy.deepcopy(catalog)

class Tests(unittest.TestCase):
    def test_replace_only_matching_identity(self):
        initial=[item(k,b"old") for k in (M+"word",S+"word",D+"word")]
        c,_=activate(empty(),initial,0)
        d,_=activate(c,[item(M+"word",b"new")],1)
        self.assertEqual(c["items"][S+"word"],d["items"][S+"word"])
        self.assertEqual(c["items"][D+"word"],d["items"][D+"word"])
        self.assertEqual(d["items"][M+"word"]["history"],[c["items"][M+"word"]["active"]])
        restored=rollback(d,M+"word",initial[0]["sha256"],2)
        self.assertEqual(restored["items"][M+"word"]["active"],c["items"][M+"word"]["active"])
    def test_off_and_empty_subject(self):
        c,_=activate(empty(),[item(M+"word",b"ok"),item(D+"word",b"ok")],0)
        self.assertEqual(len(visible_subjects(c)),2)
        c=set_visibility(c,"kssr/sk/2/matematik",False,1)
        self.assertFalse(is_visible(c,M+"word"))
        self.assertTrue(is_visible(c,D+"word"))
        self.assertEqual(visible_subjects(c),["dpk_edisi_3/sk/2/matematik"])
    def test_failed_pair_does_not_block_other_subject(self):
        with TemporaryDirectory() as td:
            root=Path(td)
            entries=[]
            for i,(key,raw) in enumerate([(M+"word",b"word"),(M+"pdf",b"FAIL"),(S+"word",b"word"),(S+"pdf",b"pdf")]):
                name=f"asset{i}"
                (root/name).write_bytes(raw)
                entries.append(dict(item(key,raw),file=name))
            manifest=root/"manifest.json"
            manifest.write_text(json.dumps({"items":entries}))
            store=Store()
            self.assertEqual(publish(manifest,Storage(),store),2)
            self.assertEqual(set(store.catalog["items"]),{S+"word",S+"pdf"})
    def test_zip_missing_pair_is_held(self):
        with TemporaryDirectory() as td:
            root=Path(td)
            archive=root/"test.zip"
            with ZipFile(archive,"w") as z:
                z.writestr("word.docx",b"word")
                z.writestr("science.pdf",b"science")
            entries=[dict(item(M+"word",b"word"),member="word.docx"),
                     dict(item(M+"pdf",b"pdf"),member="missing.pdf"),
                     dict(item("kssr/sk/2/sains/SC2-PDP-001/worksheet/pdf",b"science"),member="science.pdf")]
            manifest=root/"source.json"
            raw=archive.read_bytes()
            manifest.write_text(json.dumps({"archive_size":len(raw),"archive_sha256":hashlib.sha256(raw).hexdigest(),"items":entries}))
            target,held=unpack(archive,manifest,root)
            self.assertEqual(held,2)
            self.assertEqual(len(json.loads(target.read_text())["items"]),1)
    def test_stale_release_is_held(self):
        c,_=activate(empty(),[item(M+"word",b"old"),item(M+"pdf",b"old")],0)
        with TemporaryDirectory() as td:
            root=Path(td)
            entries=[]
            for fmt in ("word","pdf"):
                (root/fmt).write_bytes(b"new")
                entries.append(dict(item(M+fmt,b"new"),file=fmt))
            manifest=root/"manifest.json"
            manifest.write_text(json.dumps({"items":entries}))
            store=Store(c)
            self.assertEqual(publish(manifest,Storage(),store),2)
            self.assertEqual(store.catalog,c)

if __name__=="__main__":
    unittest.main()
