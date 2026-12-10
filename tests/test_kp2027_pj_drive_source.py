from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import MagicMock, patch
import json

from web import kp2027_pj_drive as drive
from web import kp2027_pj_30_single as bank

class DriveSourceTest(TestCase):
    def test_private_fetch_pins_and_rejects_redirect_and_corruption(self):
        raw=b'known good fixture'
        session=MagicMock()
        response=session.get.return_value.__enter__.return_value
        response.status_code=200
        response.iter_content.return_value=[raw]
        with patch.dict(drive.PINS,{'rph':(len(raw),sha256(raw).hexdigest())}):
            self.assertEqual(drive._download(session,'rph','opaque_id'),raw)
            self.assertFalse(session.get.call_args.kwargs['allow_redirects'])
            self.assertEqual(session.get.call_args.args[0],'https://www.googleapis.com/drive/v3/files/opaque_id')
            for status,data in [(302,raw),(403,raw),(200,b'0'*len(raw)),(200,raw+b'x')]:
                response.status_code=status
                response.iter_content.return_value=[data]
                with self.assertRaises(drive.Unavailable):
                    drive._download(session,'rph','opaque_id')

    def test_unconfigured_or_untrusted_token_origin_is_off(self):
        with TemporaryDirectory() as d, patch.object(drive,'SOURCE',Path(d)/'secret.json'):
            self.assertFalse(bank.ready({}))
            drive.SOURCE.write_text(json.dumps({'enabled':True,
               'files':{'rph':'abcdefghij1','docx':'abcdefghij2','pdf':'abcdefghij3'},
               'service_account':{'type':'service_account','token_uri':'https://example.invalid/token'}}))
            with self.assertRaises(drive.Unavailable): drive._config()
