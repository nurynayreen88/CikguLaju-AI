from hashlib import sha256
import unittest
from flask import Flask
from private_drive_assets import ApprovedBlob, Unavailable, deliver_approved, verified_stream, MEMORY_BYTES

DATA = b"synthetic binary fixture"
APPROVED = ApprovedBlob("fictionalID043", "RPH Matematik Tahun 2.docx", len(DATA), sha256(DATA).hexdigest())

class Drive:
    def __init__(self,response=200,data=DATA):
        self.status_code=response; self.data=data; self.calls=[]; self.closed=0
    def __enter__(self): return self
    def __exit__(self,*args): self.closed+=1
    def get(self,url,**kw):
        self.calls.append((url,kw))
        return self
    def iter_content(self,chunk_size):
        for i in range(0,len(self.data),chunk_size):
            yield self.data[i:i+chunk_size]

class TestDelivery(unittest.TestCase):
    def test_gate_before_google_and_revocation_during_read(self):
        d=Drive()
        with Flask(__name__).test_request_context("/"):
            self.assertIsNone(deliver_approved(APPROVED,authorize=lambda:False,session_factory=lambda:d))
            self.assertEqual(d.calls,[])
            gates=iter([True,False])
            self.assertIsNone(deliver_approved(APPROVED,authorize=lambda:next(gates),session_factory=lambda:d))
            self.assertEqual(len(d.calls),1)

    def test_same_site_attachment_without_drive_link(self):
        d=Drive()
        app=Flask(__name__)
        app.get("/bahan/rph")(lambda:deliver_approved(APPROVED,authorize=lambda:True,session_factory=lambda:d))
        with app.test_client().get("/bahan/rph",buffered=True) as response:
            self.assertEqual(response.status_code,200)
            self.assertEqual(response.data,DATA)
            self.assertEqual(response.headers["Content-Disposition"],"attachment; filename=\"RPH Matematik Tahun 2.docx\"")
            self.assertEqual(response.headers["Cache-Control"],"private, no-store")
            self.assertNotIn("Location",response.headers)
            self.assertNotIn(APPROVED.file_id,str(response.headers))
        self.assertEqual(d.calls[0][0],"https://www.googleapis.com/drive/v3/files/fictionalID043")
        self.assertFalse(d.calls[0][1]["allow_redirects"])
        self.assertEqual(d.calls[0][1]["params"]["alt"],"media")

    def test_failed_upstream_conveyed_as_generic_unavailable(self):
        for d in (Drive(302),Drive(403),Drive(404),Drive(429),Drive(206),
                  Drive(200,DATA[:-1]),Drive(200,DATA+b"x"),Drive(200,b"x"*len(DATA))):
            with self.subTest(status=d.status_code, size=len(d.data)):
                with self.assertRaisesRegex(Unavailable,"^Bahan belum tersedia$"):
                    verified_stream(APPROVED,d)

    def test_no_browser_supplied_ids_or_filenames_and_large_spooling(self):
        for bad in ("../should-not.docx","Name\nTest.pdf","other.exe"):
            with self.assertRaises(ValueError): ApprovedBlob(APPROVED.file_id,bad,len(DATA),APPROVED.digest)
        with self.assertRaises(ValueError): ApprovedBlob("http://outside.test","okay.pdf",len(DATA),APPROVED.digest)
        data=b"x"*(MEMORY_BYTES+1)
        pinned=ApprovedBlob(APPROVED.file_id,"New Set.zip",len(data),sha256(data).hexdigest())
        with verified_stream(pinned,Drive(200,data)) as stream:
            self.assertTrue(stream._rolled)
            self.assertEqual(stream.read(),data)

if __name__=="__main__": unittest.main()
