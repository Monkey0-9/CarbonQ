"""Global PyTest configuration and fixtures for CarbonQ test suite."""
import pytest
from carbonq.api.rate_limit import limiter


@pytest.fixture(autouse=True)
def disable_rate_limiter_for_tests():
    """Disables slowapi in-memory rate limiting so concurrent test runs don't hit 429."""
    limiter.enabled = False
    yield
    limiter.enabled = True
