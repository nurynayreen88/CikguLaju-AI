import unittest
from web.production_converter_preflight import run_serial_preflights, select_kp2027_probe_lessons

class TestSerialPreflights(unittest.TestCase):
    def test_order_and_failure_isolation(self):
        events=[]
        def moral():
            events.append("moral-start")
            events.append("moral-end")
        def english():
            events.append("english")
            raise TimeoutError("synthetic")
        def math():
            events.append("math")
        run_serial_preflights([("moral",moral),("english",english),("math",math)])
        self.assertEqual(events,["moral-start","moral-end","english","math"])

    def test_bounded_smoke_and_full_mode(self):
        for total in (113,151):
            bank=range(1,total+1)
            self.assertEqual(select_kp2027_probe_lessons(bank,full=False),[1,(total+1)//2,total])
            self.assertEqual(select_kp2027_probe_lessons(bank),list(bank))
        self.assertEqual(select_kp2027_probe_lessons([2],full=False),[2])
        self.assertEqual(select_kp2027_probe_lessons([8,2],full=False),[2,8])
        with self.assertRaises(ValueError):
            select_kp2027_probe_lessons([],full=False)

    def test_sample_never_claims_full_verification(self):
        from pathlib import Path
        root=Path(__file__).resolve().parents[1]
        for subject in ("pi","arabic","moral","english"):
            source=(root/"web"/f"kp2027_{subject}_y1_rph_web.py").read_text()
            probe=source.split("def check_production(",1)[1].split("def create_blueprint",1)[0]
            self.assertIn("full=True",probe)
            self.assertIn("select_kp2027_probe_lessons(APPROVED, full=full)",probe)
            self.assertIn("if full:",probe)
            self.assertIn("_SMOKE_PASS",probe)
            self.assertIn("_SMOKE_VERIFIED",probe)
            self.assertIn("_PILOT_VERIFIED",probe)
        startup=(root/"tools/run_web_production.py").read_text()
        self.assertIn('os.environ.get("CIKGULAJU_KP2027_FULL_PREFLIGHT") == "1"',startup)
        self.assertEqual(startup.count("full=_kp2027_full_preflight"),4)

    def test_ppki_startup_checks_all_words_but_bounds_shared_converter(self):
        import ast
        from pathlib import Path
        startup = (Path(__file__).resolve().parents[1] / "tools/run_web_production.py").read_text()
        original = next(n for n in ast.parse(startup).body
                        if isinstance(n, ast.FunctionDef) and n.name == "_reviewed_ppki_smoke")
        # Execute the actual startup control flow with in-memory samples.
        # Only imports, fixture construction and logging/validation dependencies
        # are replaced; the document dispatch, skip, budget and retry are unchanged.
        loop = next(n for n in original.body if isinstance(n, ast.For)
                    and isinstance(n.target, ast.Tuple) and len(n.target.elts) == 5)
        loop.iter = ast.parse(repr([(subject, 4, "1", "001", subject) for subject in ("a","b","c")]),
                              mode="eval").body
        setup = [n for n in original.body if isinstance(n, ast.Assign)
                 and any(isinstance(t, ast.Name) and t.id in {"full_pdf_audit", "pdf_slots"} for t in n.targets)]
        function = ast.FunctionDef(name="run_probe", args=original.args,
                    body=[*setup, loop], decorator_list=[])
        if hasattr(function, "type_params"):
            function.type_params = []
        tree = ast.fix_missing_locations(ast.Module(body=[function], type_ignores=[]))
        from unittest.mock import patch
        from types import SimpleNamespace
        import os
        import sys
        for full in (False, True):
            for fail in (False, True):
                calls, sleeps = [], []
                def document(s, fmt):
                    calls.append((s["subject"], fmt))
                    if fail and fmt == "pdf":
                        raise TimeoutError()
                    return object()
                reviewed = SimpleNamespace(
                    enabled=lambda s: True, document=document, bm_bbm_title=lambda *s: None,
                    local_catalog=lambda *s: [{"value":"1","lessons":[{"value":"001"}]}])
                scope = {"reviewed": reviewed, "os": os, "sleep": sleeps.append, "print": lambda *a, **k: None}
                palette = SimpleNamespace(enabled=lambda: False, subject_color=lambda code: None)
                with patch.dict(sys.modules, {"web.rph_subject_palette": palette}), patch.dict(
                    os.environ, {"CIKGULAJU_PPKI_REVIEW_FULL_PDF_PREFLIGHT": "1" if full else "0"}
                ):
                    exec(compile(tree, "<startup-pdf-budget>", "exec"), scope)
                    scope["run_probe"]()
                self.assertEqual([code for code, fmt in calls if fmt == "word"], ["a","b","c"])
                pdfs = [code for code, fmt in calls if fmt == "pdf"]
                self.assertEqual(pdfs, (["a"]*3+["b"]*3+["c"]*3) if full and fail
                                 else ["a","b","c"] if full else ["a"])
                self.assertEqual(len(sleeps), 6 if full and fail else 0)

    def test_document_imports_are_warmed_before_app_and_background_probes(self):
        import ast
        from pathlib import Path
        runner = Path(__file__).resolve().parents[1] / "tools/run_web_production.py"
        startup = ast.parse(runner.read_text())
        app = next(i for i, node in enumerate(startup.body) if isinstance(node, ast.ImportFrom)
                   and node.module == "tools.run_web_v1_preview")
        warmed = set()
        for node in startup.body[:app]:
            if not isinstance(node, ast.Try):
                continue
            if not any(isinstance(h.type, ast.Name) and h.type.id == "ImportError" for h in node.handlers):
                continue
            for inner in node.body:
                if isinstance(inner, ast.Import):
                    warmed.update(alias.name for alias in inner.names)
        self.assertTrue({"docx", "fitz"} <= warmed)

if __name__=="__main__":
    unittest.main()
