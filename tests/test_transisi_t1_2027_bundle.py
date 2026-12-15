from copy import deepcopy
from hashlib import sha256
import unittest
from unittest.mock import patch

from flask import Blueprint, Flask, jsonify
from web import transisi_t1_2027_bundle as module


class TransitionDelivery(unittest.TestCase):
    def setUp(self):
        self.app = Flask(__name__)
        bp = Blueprint("transition", __name__)
        module.register(bp)
        self.app.register_blueprint(bp)
        self.client = self.app.test_client()
        self.contents = {}
        items = deepcopy(module.ITEMS)
        catalog = {"items": {}}
        for item in items:
            raw = item["key"].encode()
            digest = sha256(raw).hexdigest()
            item.update(size=len(raw), sha256=digest)
            path = "materials-universal/v1/" + item["key"] + "/" + digest
            self.contents[path] = raw
            catalog["items"][item["key"]] = {"active": {"path": path, "size":len(raw), "sha256":digest}}
        self.catalog = catalog
        for name, value in [("ITEMS", items), ("_account", lambda: ({"rakan_pembangun": True}, None))]:
            handle = patch.object(module, name, value)
            handle.start()
            self.addCleanup(handle.stop)
        store = patch.object(module, "CatalogStore")
        store.start().return_value.load.return_value = catalog
        self.addCleanup(store.stop)
        storage = patch.object(module, "PrivateStorage")
        self.reader = storage.start().return_value.request
        self.reader.side_effect = lambda path, limit: self.contents[path.split(module.BUCKET + "/", 1)[1]]
        self.addCleanup(storage.stop)

    def test_teacher_downloads_keep_full_pupil_module_private(self):
        self.assertTrue(self.client.get(module.PREFIX).json["available"])
        for item in module.ITEMS:
            result = self.client.get(module.PREFIX + "/" + "/".join(item["key"].split("/")[-2:]))
            if "/latihan/" in item["key"]:
                self.assertEqual(result.status_code, 404)
                continue
            self.assertEqual(result.status_code, 200)
            self.assertEqual(sha256(result.data).hexdigest(), item["sha256"])
            self.assertIn(item["member"], result.headers["Content-Disposition"])

    def test_visibility_and_integrity(self):
        self.catalog["visibility"] = {"transisi":False}
        self.assertFalse(self.client.get(module.PREFIX).json["available"])
        self.assertEqual(self.client.get(module.PREFIX + "/latihan/pdf").status_code, 404)
        self.catalog.pop("visibility")
        self.reader.side_effect = lambda *args, **kwargs: b"wrong"
        self.assertEqual(self.client.get(module.PREFIX + "/latihan/pdf").status_code, 404)
        self.assertEqual(self.client.get(module.PREFIX + "/rph/pdf").status_code, 503)

    def test_access(self):
        for account,code in [({},403),(None,401)]:
            def auth():
                return (account,None) if account is not None else (None,(jsonify(error="login"),401))
            with patch.object(module,"_account",auth):
                for suffix in ["","/rph/pdf"]:
                    self.assertEqual(self.client.get(module.PREFIX + suffix).status_code,code)
        self.reader.assert_not_called()
