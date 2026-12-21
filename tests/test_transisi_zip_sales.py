import hashlib,io,os,re,sys,unittest
from pathlib import Path
from unittest.mock import patch
from flask import Flask,jsonify
ROOT=Path(__file__).resolve().parents[1]
ROOT_REPO=ROOT.parent/'kssr-pelengkap/release-arab/repo'
if ROOT_REPO.exists():
    sys.path.insert(0,str(ROOT_REPO))
    import web
    web.__path__=[str(ROOT/'web'),*web.__path__]
from web import transisi_zip_sales as sale

PROOF=b'%PDF-1.7\n'+b'A'*980
ALT=b'%PDF-1.7\n'+b'B'*980
QR=b'\x89PNG\r\n\x1a\n'+b'Q'*970
DIGEST=hashlib.sha256(QR).hexdigest()
BASE=sale.HOME
ORIGIN={'Origin':sale.BASE}

class Flow(unittest.TestCase):
    def setUp(self):
        self.rows=[];self.objects={};self.actor=None;self.reader_calls=0;self.rakan_existing=set()
        self.known_partner={44}
        app=Flask(__name__)
        app.register_blueprint(sale.bp)
        self.client=app.test_client()
        self.state=patch.dict(os.environ,{
            sale.READY_ENV:'1',sale.PARTNER_ENV:'1',sale.SALE_ENV:'1',sale.QR_ENV:DIGEST
        })
        self.state.start();self.addCleanup(self.state.stop)
        def mock_auth(*,return_account=False):
            if self.actor is None:return None,None,(jsonify(error="Login"),401)
            return {},({'telegram_user_id':self.actor,'rakan_pembangun':self.actor in self.known_partner}
                       if return_account else self.actor), None
        def mock_rest(_conf,method,where,data=None):
            keys={'sku','buyer_id','receipt_sha','id','status','amount_sen'}
            found=[r for r in self.rows if all(str(r[k])==str(w)[3:]
                     for k,w in where.items() if k in keys)]
            if method=='GET':
                offset=int(where.get('offset',0))
                return list(reversed(found))[offset:offset+int(where.get('limit',50))]
            if method=='POST':
                if any(x['receipt_sha']==data['receipt_sha'] or (
                    x['buyer_id']==data['buyer_id'] and x['status'] in ('approved','pending')) for x in self.rows):
                    raise sale.Conflict()
                self.rows.append(data.copy());return [data]
            if method=='PATCH':
                if data['bank_ref'] and any(r.get('bank_ref')==data['bank_ref'] for r in self.rows):
                    raise sale.Conflict()
                for row in found:row.update(data)
                return found
            raise AssertionError(method)
        def mock_receipt(_conf,method,path,raw=None,mime=None):
            assert path.startswith('transisi-zip-receipts/')
            if method=='POST':
                assert path not in self.objects
                self.objects[path]=raw
                return b'{}'
            return self.objects[path]
        def mock_download(_conf):
            self.reader_calls+=1
            return io.BytesIO(b'PK-test')
        for name,value in [('_auth',mock_auth),('allowed_admin_ids',lambda:{99}),('_rest',mock_rest),
            ('_receipt',mock_receipt),('_rakan_receipt_exists',lambda conf,digest:digest in self.rakan_existing),
            ('_source',lambda route,expect:(QR,'image/png')),('_pin',lambda:{'object':'test.zip'}),('_delivery_pin',lambda:{'name':'test.zip','bytes':7}),('_download_file',mock_download),('append_schedules',lambda _conf, archive, size:(archive,size))]:
            p=patch.object(sale,name,value);p.start();self.addCleanup(p.stop)
    def upload(self,payload=PROOF,headers=ORIGIN,extra=None):
        d={'receipt':(io.BytesIO(payload),'receipt.pdf'),**(extra or {})}
        return self.client.post(BASE+'/resit',headers=headers,data=d)
    def review(self,row,decision='approved',bankref='ref-987654',**override):
        return self.client.post(BASE+'/admin/'+row['id']+'/semak',headers=ORIGIN,
           data={'decision':decision,'bank_ref':bankref,'proof':row['receipt_sha'],'confirm':'1',**override})
    def assert_zip_button(self, *, available):
        res = self.client.get(BASE)
        html = res.get_data(as_text=True)
        self.assertNotRegex(html, r'<a[^>]*?href="[^"]+/zip/muat-turun"')
        self.assertEqual(html.count('>ZIP Bahan Transisi</span>'), int(available))
        self.assertEqual(html.count('aria-label="Muat Turun ZIP Bahan Transisi">Muat Turun</button>'), int(available))
        self.assertEqual(html.count('method="get" action="' + BASE + '/muat-turun"'), int(available))

    def test_guest_ineligible_and_partner_bypass_checkout(self):
        self.assertEqual(self.client.get(BASE+'/muat-turun').status_code,401)
        self.actor=12
        self.assertEqual(self.client.get(BASE+'/muat-turun').status_code,403)
        self.assertIn(b'RM10 sekali bayar',self.client.get(BASE).data)
        self.assert_zip_button(available=False)
        self.assertEqual(self.client.get(BASE+'/qr').status_code,200)
        self.actor=44
        self.assertIn(b'Tiada caj tambahan',self.client.get(BASE).data)
        self.assert_zip_button(available=True)
        self.assertNotIn(b'Hantar resit',self.client.get(BASE).data)
        self.assertEqual(self.client.get(BASE+'/qr').status_code,409)
        self.assertEqual(self.upload().status_code,303)
        self.assertEqual(self.rows,[])
        self.assertEqual(self.client.get(BASE+'/muat-turun').data,b'PK-test')
    def test_rm10_pending_review_isolated_and_unique(self):
        self.actor=12
        self.assertEqual(self.upload(headers={}).status_code,403)
        self.assertEqual(self.upload(extra={'amount':'1'}).status_code,400)
        self.assertEqual(self.upload().status_code,303)
        row=self.rows[0]
        self.assert_zip_button(available=False)
        self.assertEqual((row['status'],row['amount_sen'],row['sku']),('pending',1000,sale.SKU))
        self.assertEqual(self.client.get(BASE+'/muat-turun').status_code,403)
        self.assertEqual(self.client.get(BASE+'/admin').status_code,403)
        self.assertEqual(self.client.get(BASE+'/admin/'+row['id']+'/resit').status_code,403)
        self.assertEqual(self.review(row).status_code,403)
        self.actor=13
        self.assertEqual(self.upload().status_code,409)
        self.assertEqual(self.upload(ALT).status_code,303)
        second=self.rows[-1]
        self.actor=99
        self.assertEqual(self.client.get(BASE+'/admin/'+row['id']+'/resit').data,PROOF)
        self.assertEqual(self.review(row,confirm='0').status_code,400)
        self.assertEqual(self.review(row,proof='0'*64).status_code,409)
        self.assertEqual(self.review(row).status_code,303)
        self.assertEqual(self.review(row).status_code,409)
        self.assertEqual(self.review(second,bankref='REF 987654').status_code,409)
        self.actor=13
        self.assertEqual(self.client.get(BASE+'/muat-turun').status_code,403)
        self.actor=12
        self.assertEqual(self.client.get(BASE+'/muat-turun').data,b'PK-test')
        self.assertNotIn(b'Rakan Pembangun sudah aktif',self.client.get(BASE).data)
        self.assert_zip_button(available=True)
    def test_disable_sales_gate_still_respects_partner_and_approved_grants(self):
        self.actor=15
        self.rakan_existing.add(hashlib.sha256(PROOF).hexdigest())
        self.assertEqual(self.upload().status_code,409)
        self.assertEqual(self.upload(ALT).status_code,303)
        row=self.rows[0]
        self.actor=99
        self.assertEqual(self.review(row).status_code,303)
        self.actor=15
        with patch.dict(os.environ,{sale.SALE_ENV:'0'}):
            self.assertEqual(self.upload().status_code,404)
            self.assertEqual(self.client.get(BASE+'/muat-turun').status_code,200)
        self.actor=16
        with patch.dict(os.environ,{sale.QR_ENV:'1'*64}):
            self.assertEqual(self.client.get(BASE+'/qr').status_code,503)
        with patch.dict(os.environ,{sale.READY_ENV:'0'}):
            self.assertIn(b'Jualan ZIP Transisi belum dibuka',self.client.get(BASE).data)
            self.assertEqual(self.client.get(BASE+'/muat-turun').status_code,404)
    def test_admin_status_filters_and_read_only_history(self):
        from uuid import uuid4
        states=('pending','approved','rejected')
        seeded={}
        for state,uid in zip(states,(16,17,18)):
            r={'id':str(uuid4()),'buyer_id':uid,'sku':sale.SKU,'status':state,'receipt_sha':'a'*64}
            self.rows.append(r);seeded[state]=r['id'].encode()
        self.actor=16
        self.assertEqual(self.client.get(BASE+'/admin?status=approved').status_code,403)
        self.actor=99
        for state in states:
            res=self.client.get(BASE+'/admin',query_string={'status':state})
            self.assertEqual(res.status_code,200)
            self.assertIn(seeded[state],res.data)
            for other in set(states)-{state}:self.assertNotIn(seeded[other],res.data)
            self.assertEqual(b'Luluskan ZIP' in res.data,state=='pending')
            self.assertEqual(b'Tolak resit' in res.data,state=='pending')
        self.assertEqual(self.client.get(BASE+'/admin/pending-count').json['pending'],1)
        for q in ('status=unknown','status=pending&status=approved','page=-1','page=1000'):
            self.assertEqual(self.client.get(BASE+'/admin?'+q).status_code,400)
        self.assertEqual([x['status'] for x in self.rows],list(states))

    def test_checkout_does_not_display_admin_review_link(self):
        self.actor=99
        res=self.client.get(BASE)
        self.assertEqual(res.status_code,200)
        self.assertNotIn(b'Semak resit ZIP Transisi (admin)',res.data)
        self.assertNotIn(b'href="'+BASE.encode()+b'/admin"',res.data)
        self.assertEqual(self.client.get(BASE+'/admin').status_code,200)

    def test_admin_history_pagination(self):
        from uuid import uuid4
        self.actor=99
        self.rows.extend([{'id':str(uuid4()),'buyer_id':25,'sku':sale.SKU,'status':'approved','receipt_sha':'a'*64} for _ in range(31)])
        first=self.client.get(BASE+'/admin?status=approved')
        second=self.client.get(BASE+'/admin?status=approved&page=1')
        self.assertIn(b'Halaman Seterusnya',first.data)
        self.assertNotIn(self.rows[0]['id'].encode(),first.data)
        self.assertIn(self.rows[0]['id'].encode(),second.data)
        self.assertIn(b'Halaman Sebelum',second.data)

    def test_transisi_notification_count_is_private(self):
        self.assertEqual(self.client.get(BASE+'/admin/pending-count').status_code,401)
        self.actor=16
        self.assertEqual(self.client.get(BASE+'/admin/pending-count').status_code,403)
        with patch.object(sale,'gate',return_value=({},100)),patch.object(sale,'ready',return_value=True),patch.object(sale,'_rest',return_value=[{'id':'one'},{'id':'two'}]) as rest:
            res=self.client.get(BASE+'/admin/pending-count')
            self.assertEqual(res.json,{'pending':2,'capped':False})
            self.assertEqual(rest.call_args.args[2]['status'],'eq.pending')
            self.assertEqual(self.client.get(BASE+'/admin/pending-count?mode=all').status_code,400)
        with patch.object(sale,'gate',return_value=({},100)),patch.object(sale,'ready',return_value=True),patch.object(sale,'_rest',return_value=[{}]*101):
            self.assertEqual(self.client.get(BASE+'/admin/pending-count').json,{'pending':100,'capped':True})
    def test_checkout_ui_has_two_plans_bottom_card_and_no_second_zip_href(self):
        html=(ROOT/'web_v1_static_preview/index.html').read_text()
        js=(ROOT/'web_v1_static_preview/transisi-panel.js').read_text()
        self.assertIn('1. Rakan Pembangun',html)
        self.assertIn('2. ZIP Transisi sahaja',html)
        self.assertIn('transisiPlan=denied&&name==="transisi"',html)
        self.assertIn('id="transisi-zip-bottom"',html)
        self.assertIn('new FormData(form)',html)
        self.assertNotIn('grid.after(sale)',js)
        self.actor=16
        self.assertIn(b'id="transisi-zip-checkout"',self.client.get(BASE).data)
        self.assertEqual(sale.AMOUNT,1000)




class GuestPendingCount(unittest.TestCase):
    def setUp(self):
        from web import transisi_guest_checkout as guest
        self.guest = guest
        app = Flask(__name__)
        app.register_blueprint(guest.bp)
        self.client = app.test_client()
        self.url = guest.HOME + "/admin/pending-count"

    def test_admin_only(self):
        from werkzeug.exceptions import Unauthorized, Forbidden
        for error in (Unauthorized, Forbidden):
            with patch.object(sale, "gate", side_effect=error) as gate, patch.object(self.guest, "rest") as rest:
                self.assertEqual(self.client.get(self.url).status_code, error.code)
                gate.assert_called_once_with(admin=True)
                rest.assert_not_called()

    def test_count_submitted_guest_receipts_only_and_cap(self):
        config = {"placeholder": "test"}
        with patch.object(sale, "gate", return_value=(config, 99)), patch.object(self.guest, "rest") as rest:
            for size, count in ((0, 0), (2, 2), (101, 100)):
                rest.reset_mock()
                rest.return_value = [{"id": str(i)} for i in range(size)]
                result = self.client.get(self.url)
                self.assertEqual(result.json, {"pending": count, "capped": size == 101})
                self.assertEqual(result.headers["Cache-Control"], "private, no-store")
                rest.assert_called_once_with(config, "transisi_guest_orders",
                    where={"status": "eq.review_pending", "select": "id", "limit": "101"})
            rest.reset_mock()
            self.assertEqual(self.client.get(self.url + "?status=approved").status_code, 400)
            rest.assert_not_called()
            rest.return_value = {"error": "not a count"}
            self.assertEqual(self.client.get(self.url).status_code, 503)





from time import time as _fixture_time


class GuestReceiptPreview(unittest.TestCase):
    def setUp(self):
        from web import transisi_guest_checkout as guest
        self.guest = guest
        app = Flask(__name__)
        app.register_blueprint(guest.bp)
        self.client = app.test_client()
        self.id = "5fd4a5a9-f4e8-4bef-a5b8-6e89acd07ed3"
        self.url = guest.HOME + "/admin/" + self.id + "/resit"
        self.config = {"placeholder": "test"}

    def item(self, mime, raw, suffix):
        sha = hashlib.sha256(raw).hexdigest()
        return {"id": self.id, "revision": "e"*32, "issued_at": int(_fixture_time()), "receipt_mime": mime, "receipt_sha": sha,
                "receipt_path": "transisi-guest/" + self.id + "/" + sha + suffix,
                "reference": "TR-FIXTURE", "amount_sen": 500, "status": "review_pending"}

    def test_valid_images_and_pdf_preview_inline_and_private(self):
        mime_examples = [("application/pdf", PROOF, ".pdf"), ("image/png", QR, ".png")]
        for mime, raw, suffix in mime_examples:
            item = self.item(mime, raw, suffix)
            with patch.object(sale, "gate", return_value=(self.config, 99)) as gate, \
                    patch.object(self.guest, "require_existing"), \
                    patch.object(self.guest, "row", return_value=item), \
                    patch.object(sale, "_receipt", return_value=raw) as storage:
                res = self.client.get(self.url)
            gate.assert_called_once_with(admin=True)
            storage.assert_called_once_with(self.config, "GET", item["receipt_path"])
            self.assertEqual(res.status_code, 200)
            self.assertEqual(res.data, raw)
            self.assertEqual(res.mimetype, mime)
            self.assertEqual(res.headers["Content-Disposition"], 'inline; filename="resit-transisi' + suffix + '"')
            self.assertEqual(res.headers["Cache-Control"], "private, no-store")
            self.assertEqual(res.headers["X-Content-Type-Options"], "nosniff")
            self.assertEqual(res.headers["Cross-Origin-Resource-Policy"], "same-origin")
            self.assertEqual(res.headers["Referrer-Policy"], "no-referrer")
            self.assertIn("sandbox", res.headers["Content-Security-Policy"])
            self.assertIn("default-src 'none'", res.headers["Content-Security-Policy"])

    def test_untrusted_and_unauthorized_proof_never_render(self):
        from werkzeug.exceptions import Unauthorized, Forbidden
        for error in (Unauthorized, Forbidden):
            with patch.object(sale, "gate", side_effect=error), \
                    patch.object(self.guest, "row") as row, patch.object(sale, "_receipt") as storage:
                self.assertEqual(self.client.get(self.url).status_code, error.code)
                row.assert_not_called()
                storage.assert_not_called()
        stored_item = self.item("application/pdf", PROOF, ".pdf")
        for item, raw in [(stored_item, ALT), (self.item("application/pdf", QR, ".pdf"), QR)]:
            with patch.object(self.guest, "guest_admin", return_value=(self.config, 99)), \
                    patch.object(self.guest, "row", return_value=item), patch.object(sale, "_receipt", return_value=raw):
                res = self.client.get(self.url)
            self.assertEqual(res.status_code, 409)
            self.assertNotIn("Content-Disposition", res.headers)

    def test_admin_queue_keeps_review_form_and_opens_preview_safely(self):
        item = self.item("application/pdf", PROOF, ".pdf")
        old = self.item("image/png", QR, ".png")
        with patch.object(self.guest, "guest_admin", return_value=(self.config, 99)), \
                patch.object(self.guest, "rest", return_value=[item, old]) as rest:
            res = self.client.get(self.guest.HOME + "/admin")
        self.assertEqual(res.status_code, 200)
        self.assertEqual(rest.call_count, 1)
        self.assertIn(('href="' + self.url + '" target="_blank" rel="noopener noreferrer" referrerpolicy="no-referrer"').encode(), res.data)
        self.assertIn(b'Lihat resit', res.data)
        self.assertIn(b'Sahkan Bayaran', res.data)
        self.assertIn(b'<dialog id="receipt-preview"', res.data)
        self.assertIn(b'id="receipt-preview-review"', res.data)
        self.assertIn(b'data-receipt-review-form action="' + (self.guest.HOME + "/admin/" + self.id + "/semak").encode() + b'"', res.data)
        self.assertIn(b'name=proof value="' + item["receipt_sha"].encode() + b'"', res.data)
        self.assertIn(b'data-reference="TR-FIXTURE"', res.data)
        self.assertIn(b'Reference bayaran (kod pesanan)', res.data)
        self.assertIn(b'Salin Reference', res.data)
        self.assertIn(b'data-kind="image"', res.data)
        self.assertNotIn(b'<input name=bank_ref', res.data)
        self.assertNotIn(b'<input name=bank_ref value=', res.data)
        self.assertNotIn("buyer_receipt_ref", rest.call_args.kwargs["where"]["select"])

    def test_upload_needs_only_receipt_without_bank_approval(self):
        url = self.guest.HOME + "/resit"
        item = {"id": self.id, "revision": "e"*32, "issued_at": int(_fixture_time()), "status": "open"}
        with patch.object(self.guest, "require_existing"), \
                patch.object(self.guest, "conf", return_value=self.config), \
                patch.object(self.guest, "order_cookie", return_value=item), \
                patch.object(self.guest, "signing_key", return_value=b"f"*32), \
                patch.object(self.guest, "change") as change, \
                patch.object(sale, "_rakan_receipt_exists", return_value=False), \
                patch.object(sale, "_rest", return_value=[]), \
                patch.object(sale, "_receipt") as storage:
            for extra in ({}, {"buyer_receipt_ref": "OLD-FORM-123"}):
                res = self.client.post(url, headers=ORIGIN,
                    data={"receipt": (io.BytesIO(PROOF), "fixture.pdf"), "contact_email": "teacher@example.test", **extra})
                self.assertEqual(res.status_code, 303)
                config, record, expected_old, patch_data = change.call_args.args
                self.assertEqual((config, record, expected_old), (self.config, item, "open"))
                self.assertEqual(patch_data["status"], "review_pending")
                self.assertNotIn("buyer_receipt_ref", patch_data)
                self.assertNotIn("bank_ref", patch_data)
                self.assertNotIn("reviewer_id", patch_data)

    def test_order_form_uses_only_generated_payment_reference(self):
        with self.client.application.test_request_context():
            response = self.guest.page("Pesanan", "order", order={
                "status": "open", "reference": "TR-FIXTURE", "amount_sen": 500})
        self.assertIn(b'Reference / Payment Details', response.data)
        self.assertIn(b'Reference bayaran', response.data)
        self.assertIn(b'Salin Reference', response.data)
        self.assertIn(b'name=receipt', response.data)
        self.assertNotIn(b'name=buyer_receipt_ref', response.data)



class BrightDriveDemandTests(unittest.TestCase):
    def setUp(self):
        from web import bright_drive_client as drive
        self.drive=drive
        original=(drive._archive,drive._preparing,drive._retry_at)
        self.addCleanup(lambda: self._restore(original))
        self._restore((None,False,0.0))
        patcher=patch.object(drive,"enabled",return_value=True)
        patcher.start()
        self.addCleanup(patcher.stop)
    def _restore(self, state):
        self.drive._archive,self.drive._preparing,self.drive._retry_at=state
    def test_demand_only_single_worker(self):
        m=self.drive
        with patch.object(m,"Thread") as thread:
            self.assertEqual(m.preparation(),"idle")
            thread.assert_not_called()
            self.assertEqual(m.preparation(start=True),"preparing")
            self.assertEqual(m.preparation(start=True),"preparing")
            self.assertEqual(m.preparation(),"preparing")
            thread.assert_called_once()
            thread.return_value.start.assert_called_once()
    def test_cold_503_retry_once_then_cache(self):
        from urllib.error import HTTPError
        m=self.drive
        count=0
        def read():
            nonlocal count
            count+=1
            if count==1:
                raise HTTPError("https://example.test",503,"fixture",{},None)
            m._archive=b"fixture"
            return m._archive
        with patch.object(m,"_wake") as wake,patch.object(m,"read_archive",side_effect=read),patch.object(m.time,"sleep") as sleep:
            m._prepare_worker()
            wake.assert_called_once()
            sleep.assert_called_once_with(10)
            self.assertEqual(count,2)
            self.assertEqual(m.preparation(),"ready")
    def test_429_respects_cooldown_and_does_not_retry(self):
        from urllib.error import HTTPError
        m=self.drive
        for stage in ("probe","read"):
            with self.subTest(stage=stage),patch.object(m,"_wake") as wake,patch.object(m,"read_archive") as read,patch.object(m.time,"sleep") as sleep,patch.object(m.time,"monotonic",return_value=100):
                self._restore((None,False,0.0))
                (wake if stage=="probe" else read).side_effect=HTTPError("https://example.test",429,"fixture",{"Retry-After":"1800"},None)
                m._prepare_worker()
                self.assertEqual(m._retry_at,1900)
                self.assertEqual(m.preparation(start=True),"unavailable")
                self.assertEqual(read.call_count,0 if stage=="probe" else 1)
                sleep.assert_not_called()
    def test_integrity_failure_not_retried(self):
        m=self.drive
        with patch.object(m,"_wake"),patch.object(m,"read_archive",side_effect=ValueError("fixture integrity")) as read:
            m._prepare_worker()
            read.assert_called_once()
            self.assertEqual(m.preparation(start=True),"unavailable")

    def test_actual_route_checks_entitlement_before_prepare_and_final_reserve(self):
        from web import rph_partner_zip as partner
        app=Flask(__name__)
        app.register_blueprint(partner.make_blueprint())
        client=app.test_client()
        data=dict(zip(("curriculum","year","subject"),self.drive.SELECTION))
        cfg={"account_backend":"supabase","CIKGULAJU_WEB_SESSION_SECRET":"fixture"}
        with patch.dict(os.environ,{"CIKGULAJU_PARTNER_WORD_ZIP":"1"}),patch.object(partner,"_account",return_value=({"telegram_user_id":44,"rakan_pembangun":True},None)) as account,patch.object(partner,"_config",return_value=cfg),patch.object(self.drive,"preparation",return_value="idle") as prepare,patch.object(partner,"_signed",return_value="/fixture") as sign,patch.object(partner,"_post",return_value=True) as reserve:
            path="/api/web/rph/partner-word-zip"
            r=client.get(path,query_string=data)
            self.assertEqual(r.status_code,200)
            self.assertFalse(r.json["available"])
            self.assertTrue(r.json["preparation_available"])
            prepare.assert_called_once_with(start=False)
            prepare.reset_mock()
            self.assertEqual(client.post(path,json=data).status_code,400)
            prepare.assert_not_called()
            account.return_value=({"telegram_user_id":44,"rakan_pembangun":False},None)
            self.assertEqual(client.post(path,json=data,headers={"Origin":partner.ORIGIN}).status_code,403)
            prepare.assert_not_called()
            account.return_value=({"telegram_user_id":44,"rakan_pembangun":True},None)
            prepare.return_value="preparing"
            for _ in range(3):
                self.assertEqual(client.post(path,json=data,headers={"Origin":partner.ORIGIN}).status_code,202)
            sign.assert_not_called()
            reserve.assert_not_called()
            prepare.return_value="ready"
            r=client.post(path,json=data,headers={"Origin":partner.ORIGIN})
            self.assertEqual(r.status_code,200)
            self.assertEqual(r.json["url"],"/fixture")
            sign.assert_called_once()
            reserve.assert_called_once()
    def test_signed_route_rechecks_expiry_after_read(self):
        from web import rph_partner_zip as partner
        app=Flask(__name__)
        app.register_blueprint(partner.make_blueprint())
        client=app.test_client()
        cfg={"CIKGULAJU_WEB_SESSION_SECRET":"fixture"}
        with patch.object(partner,"_config",return_value=cfg),patch.object(self.drive,"valid",side_effect=[True,False]),patch.object(self.drive,"read_archive",return_value=b"fixture") as read:
            r=client.get(self.drive.ROUTE,query_string={"token":"fixture"})
            self.assertEqual(r.status_code,403)
            self.assertNotIn(b"fixture",r.data)
            read.assert_called_once()

if __name__=='__main__':unittest.main()
