import hashlib
import unittest
from flask import Flask
from tools.drive_delivery_v1_ticket import Asset,Delivery,Denied,Unavailable,LimitReached
from urllib.parse import urlsplit

class TestDelivery(unittest.TestCase):
 def setUp(self):
    self.blob=b"PK\x03\x04 test archive"
    self.asset=Asset("archive-first","Teacher.zip",len(self.blob),hashlib.sha256(self.blob).hexdigest())
    self.session="authenticated-session-1";self.other="authenticated-session-2"
    self.now=1000;self.approved={"order-1"};self.revoked=False;self.member_uses=0;self.reads=0
    def access(alias,scope,ref,session):
      return not self.revoked and alias==self.asset.alias and session==self.session and ((scope=="member" and ref=="") or (scope=="sale" and ref in self.approved))
    def reserve(alias,session):
      if self.member_uses>=5:return False
      self.member_uses+=1;return True
    def reader(a):
      self.reads+=1
      yield self.blob
    self.delivery=Delivery([self.asset],b"k"*32,reader,access,reserve,clock=lambda:self.now)
    app=Flask(__name__);app.register_blueprint(self.delivery.blueprint("session_cookie"));self.client=app.test_client()
    self.client.set_cookie("session_cookie",self.session)
 def issue(self,scope="member",ref=""):
    return self.delivery.issue(self.asset.alias,scope,ref,self.session)
 def test_exact_attachment_and_no_drive_url(self):
    u=self.issue();self.assertNotIn("drive.google",u)
    result=self.client.get(u)
    self.assertEqual(result.status_code,200);self.assertEqual(result.data,self.blob)
    self.assertIn("attachment",result.headers["Content-Disposition"])
    self.assertEqual(result.headers["Cache-Control"],"private, no-store")
    self.assertEqual(self.member_uses,1)
    result.close()
    with self.client.get(u) as second:self.assertEqual(second.status_code,200)
    self.assertEqual(self.member_uses,1)
 def test_wrong_session_and_expiry(self):
    u=self.issue();self.client.set_cookie("session_cookie",self.other)
    self.assertEqual(self.client.get(u).status_code,403)
    self.client.set_cookie("session_cookie",self.session);self.now+=121
    self.assertEqual(self.client.get(u).status_code,403)
 def test_guest_and_revoked(self):
    with self.assertRaises(Denied):self.delivery.issue(self.asset.alias,"member","",self.other)
    u=self.issue();self.revoked=True
    self.assertEqual(self.client.get(u).status_code,403)
 def test_paid_order_and_revocation(self):
    with self.assertRaises(Denied):self.issue("sale","unapproved")
    u=self.issue("sale","order-1")
    with self.client.get(u) as response:self.assertEqual(response.status_code,200)
    self.assertEqual(self.member_uses,0)
    self.approved.clear();self.assertEqual(self.client.get(u).status_code,403)
 def test_tampered_ticket(self):
    u=self.issue();u=u[:-1]+("f" if u[-1]!="f" else "e")
    self.assertEqual(self.client.get(u).status_code,403)
 def test_quota_five(self):
    for _ in range(5):self.issue()
    with self.assertRaises(LimitReached):self.issue()
    self.assertEqual(self.member_uses,5)
 def test_wrong_archive_integrity_no_quota(self):
    self.blob=b"x"*len(self.blob)
    with self.assertRaises(Unavailable):self.issue()
    self.assertEqual(self.member_uses,0)
 def test_reader_failure_no_quota(self):
    def failed(_):raise OSError("upstream")
    self.delivery.reader=failed
    with self.assertRaises(Unavailable):self.issue()
    self.assertEqual(self.member_uses,0)
 def test_invalid_alias(self):
    with self.assertRaises(Denied):self.delivery.issue("random-archive","member","",self.session)

if __name__=="__main__":unittest.main()
