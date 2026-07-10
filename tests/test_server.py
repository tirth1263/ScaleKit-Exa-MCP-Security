import pytest

from scalekit_exa_mcp.server import _validate_result_count, _validate_url


@pytest.mark.parametrize("value", [1, 10, 100])
def test_valid_result_counts(value: int) -> None:
    _validate_result_count(value)


@pytest.mark.parametrize("value", [0, 101, -5])
def test_invalid_result_counts(value: int) -> None:
    with pytest.raises(ValueError):
        _validate_result_count(value)


@pytest.mark.parametrize("value", ["https://example.com/a", "http://localhost:3000"])
def test_valid_reference_urls(value: str) -> None:
    _validate_url(value)


@pytest.mark.parametrize("value", ["file:///etc/passwd", "example.com", "javascript:x"])
def test_invalid_reference_urls(value: str) -> None:
    with pytest.raises(ValueError):
        _validate_url(value)
