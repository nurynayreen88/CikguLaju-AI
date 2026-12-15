"""Exercise the optional-subject list without opening teaching archives."""
from unittest import TestCase
from unittest.mock import patch
from flask import Flask
from web import ppki_kp2027_reference_v1 as ref
from web import ppki_pi_duration_release as pi, ppki_pm_release as pm


class OptionalSubjectIndexTests(TestCase):
    def test_actual_gate_does_not_list_other_teachers_preview(self):
        app = Flask(__name__)
        app.register_blueprint(ref.create_blueprint())
        c = app.test_client()
        path = ref.API + "/optional-subjects"
        cfg = {"account_backend": "supabase", "CIKGULAJU_WEB_SESSION_SECRET": "fixture"}
        account = {"authenticated": True, "telegram_user_id": 12}
        pi_row = {"code": pi.CODE, "label": pi.LABEL, "items": [{}] * 192}
        pm_row = {"code": pm.CODE, "label": pm.LABEL, "items": [{}] * 19}
        expected_pm = {"code": pm.CODE, "label": pm.LABEL, "count": 19}

        with patch.object(ref, "enabled", return_value=True), \
             patch.object(ref, "_config", return_value=cfg), \
             patch.object(ref, "verify_session_ticket", return_value=None) as ticket, \
             patch.object(ref, "_lookup", return_value=account) as lookup, \
             patch.object(ref, "has_active_paid_access", return_value=False) as paid, \
             patch.object(pi, "manifest", return_value=pi_row), \
             patch.object(pm, "manifest", return_value=pm_row), \
             patch.object(pi, "publication", return_value=("preview", 99)) as publication, \
             patch.object(pm, "publication", return_value=("live", None)), \
             patch.object(ref, "archive_bytes", side_effect=AssertionError("Do not open archives")) as archive:
            self.assertEqual(c.get(path).status_code, 401)
            lookup.assert_not_called()
            ticket.return_value = 12
            response = c.get(path)
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response.headers["Cache-Control"], "no-store, private")
            self.assertEqual(response.json["subjects"], [expected_pm])
            lookup.assert_called_once_with(cfg, 12)
            publication.return_value = ("preview", 12)
            self.assertEqual(c.get(path).json["subjects"], [expected_pm])
            paid.return_value = True
            self.assertEqual(c.get(path).json["subjects"], [
                {"code": pi.CODE, "label": pi.LABEL, "count": 192}, expected_pm])
            archive.assert_not_called()
