"""Request-scoped, bounded options read for the BM Tema/Unit selector."""
from concurrent.futures import ThreadPoolExecutor
from functools import lru_cache


class _RequestBmSource:
    def __init__(self, source):
        self._source = source
        self.list_bm_themes = lru_cache(maxsize=4)(source.list_bm_themes)
        self.list_bm_units = lru_cache(maxsize=4)(source.list_bm_units)
        self.list_bm_topics = lru_cache(maxsize=4)(source.list_bm_topics)

    def __getattr__(self, name):
        return getattr(self._source, name)


def unit_catalog(source, release, pkjr, year, theme, unit):
    """Retain exact legacy keys, overlays, validation and whole-request failures."""
    source = _RequestBmSource(source)
    is_road_safety = theme == pkjr.THEME
    if is_road_safety:
        topics = pkjr.choices(year, "bm-topics", unit, "")
    else:
        topics = release.topics(source, year, theme, unit)
    valid = [str(item["value"]) for item in topics
             if item.get("value") is not None and item.get("label")]
    if len(valid) > 128:
        raise ValueError("BM unit has too many topics")

    def topic_pdps(topic):
        if is_road_safety:
            items = pkjr.choices(year, "bm-pdp", unit, topic)
        else:
            items = release.new_pdps(source, year, theme, unit, topic)
            if items is None:
                items = source.list_bm_pdps(year, theme, unit, topic)
        return {"topic": topic, "items": items}

    if len(valid) < 2:
        topic_lists = [topic_pdps(topic) for topic in valid]
    else:
        with ThreadPoolExecutor(max_workers=min(4, len(valid))) as pool:
            topic_lists = list(pool.map(topic_pdps, valid))
    return {"topics": topics, "topicLists": topic_lists}
