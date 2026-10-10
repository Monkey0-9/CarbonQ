"""Global PyTest configuration and fixtures for CarbonQ test suite."""

import pytest

from carbonq.api.rate_limit import limiter
from carbonq.db.session import init_db


@pytest.fixture(scope="session", autouse=True)
def setup_test_db():
    """Initializes database schema and seeds emission factors for the test session."""
    init_db()


@pytest.fixture(autouse=True)
def disable_rate_limiter_for_tests():
    """Disables slowapi in-memory rate limiting so concurrent test runs don't hit 429."""
    limiter.enabled = False
    yield
    limiter.enabled = True
