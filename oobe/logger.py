#!/usr/bin/env python3
import logging
import time
from functools import wraps

LOG_PATH = "/tmp/spore-oobe.log"
logging.basicConfig(
    level=logging.DEBUG,
    format="[%(asctime)s.%(msecs)03d] [%(levelname)s] %(message)s",
    datefmt="%H:%M:%S",
    handlers=[
        logging.FileHandler(LOG_PATH, mode="w", encoding="utf-8"),
        logging.StreamHandler(),
    ],
)
log = logging.getLogger("spore-oobe")

def profile_draw(name: str):
    def dec(fn):
        @wraps(fn)
        def wrapper(*args, **kwargs):
            t0 = time.perf_counter()
            res = fn(*args, **kwargs)
            dt = (time.perf_counter() - t0) * 1000.0
            if dt > 8.0:
                log.warning("SLOW DRAW [%s]: %.2f ms (target < 16.6 ms)", name, dt)
            return res
        return wrapper
    return dec
