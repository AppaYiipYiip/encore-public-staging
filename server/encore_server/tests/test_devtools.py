"""The test browser's own helper: a browser that does not start must say why (a CI run twice said only "the browser did not start")."""

from __future__ import annotations

import sys

import pytest

from tests.devtools import Browser


def test_a_browser_that_ends_at_once_is_reported_with_what_it_said() -> None:
    # Python takes none of a browser's flags: it says so and ends, like a browser that cannot start.
    with pytest.raises(AssertionError) as caught, Browser(sys.executable):
        pass
    message = str(caught.value)
    assert "ended with 2" in message
    assert "headless" in message
