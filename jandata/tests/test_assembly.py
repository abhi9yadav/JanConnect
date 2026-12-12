import pytest

from jandata.collectors.district.assembly import parse_table
from jandata.collectors.district.candidates import parse_register


@pytest.mark.parametrize("content", [
    b"1|A|Party\n2|A|Party",
    b"1|A|Party\n2|<script>|Party",
    b"1|A|Party",
    b"1|A|Party\n3|B|Party",
])
def test_invalid_register(content):
    with pytest.raises(ValueError):
        parse_register(content, 2)


@pytest.mark.parametrize("data", [
    b"1|1- A|2- B\n2|1- A|3- C",
    b"1|1- A|2- B\n2|3- C|2- D",
    b"1|1- A|2- B",
    b"1|1- <script>|2- B\n2|3- C|2- B",
    b"1|1- A|2- B\n3|3- C|2- B",
])
def test_bad_tables(data):
    with pytest.raises(ValueError):
        parse_table(data, 2)


def test_assembly_column_first():
    assert parse_table(b"1|12- A|3- B", 1) == {"12": ("A", "3", "B")}
