from datetime import datetime, timezone
from pathlib import Path
from unittest import TestCase
from unittest.mock import patch
import re

from flask import Flask
from web.web_payment_routes import bp

class StableRakanPriceTests(TestCase):
    def test_price_has_no_switch_on_either_of_the_cancelled_deadlines(self):
        app=Flask(__name__)
        app.register_blueprint(bp)
        client=app.test_client()
        for day in (14,15,16,17,18):
            with self.subTest(day=day), patch("web.web_payment_routes.datetime") as dt:
                dt.now.return_value=datetime(2026,12,day,0,3,tzinfo=timezone.utc)
                response=client.get("/api/web/rakan-price")
                self.assertEqual(response.status_code,200)
                self.assertEqual(response.json,{"amount":"20.00","switch_at":None})

    def test_header_offer_uncluttered_and_sidebar_destinations_still_present(self):
        html=Path("web_v1_static_preview/index.html").read_text()
        self.assertRegex(html,r'<header class="header site-header"[^\n]+</header>\s*<section class="rakan-header-promo"')
        self.assertIn("Rakan Pembangun: RM20 sekali bayar",html)
        for removed in ("data-rakan-countdown","guide-shortcuts","rakan-countdown.js","RM30"):
            self.assertNotIn(removed,html)
        sidebar=re.search(r'<aside class="app-sidebar"[\s\S]*?</aside>',html).group()
        for label in ("/menu/rph-pantas","/menu/sediakan-rph","/menu/rpt-2027"):
            self.assertIn('href="'+label+'"',sidebar)
