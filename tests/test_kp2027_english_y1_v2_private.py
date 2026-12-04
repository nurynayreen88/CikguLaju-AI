import unittest
from unittest.mock import patch
from hashlib import sha256
from web import kp2027_english_y1_v2_private as v2

class PrivateArchiveTests(unittest.TestCase):
    def test_archive_assembly_and_tampering(self):
        sample=b"abcdef"
        rows=[{"part_no":1,"payload":"\\x616263"},{"part_no":2,"payload":"\\x646566"}]
        with patch.multiple(v2, PART_BYTES=[3,3], ARCHIVE_BYTES=6, DIGEST=sha256(sample).hexdigest()):
            self.assertEqual(v2.assemble(rows),sample)
            with self.assertRaises(ValueError):
                v2.assemble(rows[::-1])
            with self.assertRaises(ValueError):
                v2.assemble(rows[:1])
            with self.assertRaises(ValueError):
                v2.assemble([rows[0],{"part_no":2,"payload":"\\x646567"}])
    def test_version_and_unit(self):
        self.assertEqual(v2.LABEL,"V2 (Text Book Based)")
        self.assertEqual(len(v2.EXPECTED),150)
        self.assertEqual(v2.public_items({1:{"unit":1,"unit_name":"Hello, Friends!","title":"My name","learning_standard":"2.2.2"}}),
                         [{"no":1,"unit":"Unit 1: Hello, Friends!","tajuk":"My name","sp":"2.2.2"}])
    def test_no_public_config(self):
        with self.assertRaises(ValueError):
            v2.fetch_archive("https://wrong.example","x"*40)
        with self.assertRaises(ValueError):
            v2.fetch_archive(v2.HOST,"sb_publishable_"+"x"*40)
    def test_version_flag_separate(self):
        from web.kp2027_english_y1_rph_web import FLAG,create_blueprint
        from flask import Flask
        self.assertNotEqual(FLAG,v2.FLAG)
        app=Flask(__name__)
        app.register_blueprint(create_blueprint())
        app.register_blueprint(create_blueprint(v2=True))
        with patch.dict("os.environ",{v2.FLAG:"0"},clear=False):
            c=app.test_client()
            self.assertEqual(c.get("/api/kp2027/sk/tahun-1/bahasa-inggeris-sk-v2/available").status_code,503)
            self.assertEqual(c.post("/api/kp2027/sk/tahun-1/bahasa-inggeris-sk-v2/download").status_code,503)
if __name__=="__main__":
    unittest.main()
