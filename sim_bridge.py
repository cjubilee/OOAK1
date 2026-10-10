"""
OOAK Simulation Bridge — shared thread-local capture mechanism.
Used by app.py (to intercept replies) and simulator_web.py (to capture them).
"""
import threading

_local = threading.local()


def is_active():
    """True when a simulator request is being processed."""
    return getattr(_local, 'captures', None) is not None


def capture(to_number, body):
    """Called by app.py's reply(). Returns True if message was captured."""
    if is_active():
        _local.captures.append((to_number, body))
        return True
    return False


def begin():
    """Start a new capture session (for one simulator request)."""
    _local.captures = []


def end():
    """End capture and return the captured list."""
    result = getattr(_local, 'captures', [])
    _local.captures = None
    return result