"""Temporary Windows power request for active offline report generation."""
from contextlib import contextmanager
import ctypes
import sys

ES_CONTINUOUS = 0x80000000
ES_SYSTEM_REQUIRED = 0x00000001
ES_DISPLAY_REQUIRED = 0x00000002


@contextmanager
def keep_awake(*, display=False, enabled=True, platform=None, setter=None):
    """Run on the generating thread; release the request on exit/interruption.

    Does not change persistent power settings or override manual sleep/lid close.
    Non-Windows systems are unchanged. API failure is reported, not hidden.
    """
    platform = sys.platform if platform is None else platform
    if not enabled or platform != 'win32':
        yield False
        return
    if setter is None:
        setter = ctypes.windll.kernel32.SetThreadExecutionState
        setter.argtypes = [ctypes.c_uint32]
        setter.restype = ctypes.c_uint32
    flags = ES_CONTINUOUS | ES_SYSTEM_REQUIRED | (ES_DISPLAY_REQUIRED if display else 0)
    if not setter(flags):
        print('WARNING: Windows keep-awake request failed. Check AC sleep settings before leaving the batch unattended.', flush=True)
        yield False
        return
    print('Windows keep-awake active' + (' (system and display).' if display else ' (system only).'), flush=True)
    try:
        yield True
    finally:
        if not setter(ES_CONTINUOUS):
            print('WARNING: Windows could not clear the power request; it ends when this process exits.', flush=True)
        else:
            print('Windows keep-awake released.', flush=True)
