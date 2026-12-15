import time
import unittest
from threading import Lock
from types import SimpleNamespace

from web.bm_unit_options import unit_catalog


class Source:
    def __init__(self):
        self.lock = Lock()
        self.active = 0
        self.peak = 0
        self.themes_calls = 0
        self.topics_calls = 0
        self.units_calls = 0
        self.fail = False

    def list_bm_themes(self, year):
        self.themes_calls += 1
        return []

    def list_bm_units(self, year, theme):
        self.units_calls += 1
        return []

    def list_bm_topics(self, year, theme, unit):
        self.topics_calls += 1
        return ([{"value": str(n), "label": f"Topic {n}"} for n in range(6)]
                + [{"value": None, "label": "Ignored"}])

    def list_bm_pdps(self, year, theme, unit, topic):
        if self.fail and topic == "4":
            raise ValueError("source refused")
        with self.lock:
            self.active += 1
            self.peak = max(self.peak, self.active)
        try:
            time.sleep(0.02)
            return [{"value": f"native-{topic}"}]
        finally:
            with self.lock:
                self.active -= 1


def topics(source, year, theme, unit):
    source.list_bm_themes(year)
    source.list_bm_units(year, theme)
    return source.list_bm_topics(year, theme, unit)


def premium(source, year, theme, unit, topic):
    topics(source, year, theme, unit)
    return [{"value": "premium-2"}] if topic == "2" else None


release = SimpleNamespace(topics=topics, new_pdps=premium)
pkjr = SimpleNamespace(THEME="PKJR", choices=lambda y, kind, unit, topic: (
    [{"value": "safety", "label": "Keselamatan"}] if kind == "bm-topics" else [{"value": topic}]
))


class UnitCatalogueTests(unittest.TestCase):
    def test_native_and_premium_are_preserved_with_bounded_parallelism(self):
        source = Source()
        data = unit_catalog(source, release, pkjr, 2, "Theme", "Unit")
        self.assertEqual([x["topic"] for x in data["topicLists"]], list("012345"))
        self.assertEqual([x["items"][0]["value"] for x in data["topicLists"]],
                         ["native-0", "native-1", "premium-2", "native-3", "native-4", "native-5"])
        self.assertEqual((source.themes_calls, source.units_calls, source.topics_calls), (1, 1, 1))
        self.assertTrue(1 < source.peak <= 4)
        unit_catalog(source, release, pkjr, 2, "Theme", "Unit")
        self.assertEqual((source.themes_calls, source.units_calls, source.topics_calls), (2, 2, 2))

    def test_safety_uses_original_resolver_only(self):
        source = Source()
        data = unit_catalog(source, release, pkjr, 2, "PKJR", "Unit")
        self.assertEqual(data["topicLists"], [{"topic": "safety", "items": [{"value": "safety"}]}])
        self.assertEqual((source.themes_calls, source.units_calls, source.topics_calls), (0, 0, 0))

    def test_source_error_rejects_whole_result(self):
        source = Source()
        source.fail = True
        with self.assertRaisesRegex(ValueError, "source refused"):
            unit_catalog(source, release, pkjr, 2, "Theme", "Unit")
