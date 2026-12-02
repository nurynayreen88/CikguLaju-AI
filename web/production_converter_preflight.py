"""Run synthetic converter preflights one at a time without altering customer traffic."""
import logging

def run_serial_preflights(probes):
    log = logging.getLogger("gunicorn.error")
    for name, check in probes:
        log.info("CONVERTER_PREFLIGHT_START %s", name)
        try:
            check()
        except Exception as exc:
            log.warning("CONVERTER_PREFLIGHT_EXCEPTION %s %s", name, type(exc).__name__)
        finally:
            log.info("CONVERTER_PREFLIGHT_FINISH %s", name)
