"""Render one first and one dense published PSV plan, and compare exact content."""
import io
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest
from unittest.mock import patch

import fitz
from docx import Document
from docx.oxml.ns import qn
from web import psv_ordinary_release_20261207 as psv
from web import rph_black_type as house

class ReviewedRenderer(unittest.TestCase):
    def test_psv_real_renderer_preserves_text_and_fills(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp);exe=shutil.which("soffice")
            for year in psv.YEARS:
                plans=[psv.plan(year,n) for n in range(1,43)]
                self.assertTrue(all(plans))
                plan=max(plans,key=lambda row:len(json.dumps(row,ensure_ascii=False)))
                old=io.BytesIO()
                with patch.dict(os.environ,{house.FLAG:"0"}):
                    psv.render_word(plan,old)
                new=io.BytesIO()
                with patch.dict(os.environ,{house.FLAG:"1"}):
                    psv.render_word(plan,new)
                before,after=Document(old),Document(new)
                self.assertEqual(before.element.xpath(".//w:t/text()"),after.element.xpath(".//w:t/text()"))
                getfills=lambda d:[n.get(qn("w:fill")) for n in d.element.xpath(".//w:shd")]
                self.assertEqual(getfills(before),getfills(after))
                (p/f"PSV-{year}.docx").write_bytes(new.getvalue())
            subprocess.run([exe,"-env:UserInstallation="+(p/"lo").as_uri(),"--headless",
                            "--convert-to","pdf","--outdir",tmp,*map(str,p.glob("*.docx"))],
                            check=True,timeout=90,capture_output=True)
            for year in psv.YEARS:
                with fitz.open(p/f"PSV-{year}.pdf") as d:
                    self.assertEqual(len(d),1,year)
                    page=d[0]
                    self.assertAlmostEqual(page.rect.width,595.3,delta=2)
                    self.assertAlmostEqual(page.rect.height,841.9,delta=2)
                    for b in page.get_text("dict")["blocks"]:
                        for line in b.get("lines",[]):
                            for s in line["spans"]:
                                if s["text"].strip():
                                    self.assertEqual(s["color"],0)
