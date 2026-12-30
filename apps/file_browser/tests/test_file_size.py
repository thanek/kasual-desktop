import pytest

from file_size import human_size


@pytest.mark.parametrize("size, text", [
    (0, "0 B"),
    (1023, "1023 B"),
    (1024, "1.0 KB"),
    (1536, "1.5 KB"),
    (1024 ** 2, "1.0 MB"),
    (1024 ** 3, "1.0 GB"),
    (1024 ** 4, "1.0 TB"),
    (1024 ** 5, "1.0 PB"),
])
def test_a_size_is_given_in_its_largest_unit(size, text):
    assert human_size(size) == text
