import json
from pathlib import Path
from unittest import TestCase,mock

from flask import Blueprint,Flask
from web import transisi_house_release as release, transisi_sk_133 as route
from web.transisi_zip_sales import _delivery_pin


class TransisiHouseV4(TestCase):
    def setUp(self):
        self.addCleanup(release.active.cache_clear)
        self.addCleanup(route._house_pack.cache_clear)
        release.active.cache_clear()
        route._house_pack.cache_clear()

    def test_no_marker_or_wrong_marker_keeps_house_v3(self):
        v3=release.pins("house-v3")
        for bad in (b'{}', json.dumps(v3).encode()):
            with mock.patch.object(route,"_read",side_effect=lambda path,limit: bad if "v4" in path else json.dumps(v3).encode()):
                release.active.cache_clear()
                self.assertEqual(release.item("web"),v3["web"])
                self.assertEqual(_delivery_pin(),v3["checkout"])

    def test_v4_access_routes_and_unchanged_pdp(self):
        v4=release.pins("house-v4")
        new_pdf=b'%PDF-1.7 test fixture '+b'x'*1050
        old_pdf=b'%PDF-1.7 legacy '+b'x'*1050
        app=Flask(__name__);bp=Blueprint("transisi_test",__name__)
        status=[401]
        route.register(bp,lambda:status[0],lambda:403);app.register_blueprint(bp)
        client=app.test_client()
        def member(name,limit=7_000_000,archive=None):
            return new_pdf if name.startswith(("lembaran/","panduan/")) and archive==b"v4" else old_pdf
        with mock.patch.object(route,"_read",return_value=json.dumps(v4).encode()), mock.patch.object(route,"published",return_value=True),mock.patch.object(route,"_house_pack",return_value=b"v4"),mock.patch.object(route,"_sheet_pack",return_value=b"old"),mock.patch.object(route,"_support_pack",return_value=b"old"),mock.patch.object(route,"_read_member",side_effect=member):
            self.assertEqual(_delivery_pin(),v4["checkout"])
            target=route.PREFIX+"/pdp/M4-BA-01/"
            for code in (401,403):
                status[0]=code;self.assertEqual(client.get(target+"lembaran").status_code,code)
            status[0]=200
            self.assertEqual(client.get(target+"lembaran?edisi=semakan").status_code,403)
            for fmt in ("lembaran","panduan"):
                self.assertEqual(client.get(target+fmt).data,new_pdf)
                self.assertEqual(client.get(route.PREFIX+"/pdp/M1-AM-01/"+fmt).data,old_pdf)
            self.assertEqual(client.get(route.PREFIX+"/pdp/M4-BA-99/lembaran").status_code,404)
