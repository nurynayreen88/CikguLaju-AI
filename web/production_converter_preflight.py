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


def select_kp2027_probe_lessons(approved, *, full=True):
    """Bound routine startup checks; full verification remains an explicit mode."""
    numbers = sorted(set(approved))
    if not numbers:
        raise ValueError("Empty KP2027 probe inventory")
    if full:
        return numbers
    return sorted({numbers[0], numbers[(len(numbers)-1)//2], numbers[-1]})
