"""Shared rate limiter (separate module to avoid gateway/router import cycles)."""

from slowapi import Limiter
from slowapi.util import get_remote_address

from carbonq.core.config import get_settings

limiter = Limiter(key_func=get_remote_address, default_limits=[get_settings().RATE_LIMIT])
