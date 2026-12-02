import pytest

from terrain.need import need


def test_need_returns_the_value():
    assert need(0, "count") == 0
    assert need("", "text") == ""


def test_need_names_what_is_missing():
    with pytest.raises(RuntimeError, match="the PR is missing"):
        need(None, "the PR")
