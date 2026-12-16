# Tests for pipeline/codes.py: the code -> label lookups.
from pipeline import codes


def test_code_int_handles_every_way_penndot_writes_codes():
    for raw in ["3", "03", "3.0", 3, " 3 "]:
        assert codes.code_int(raw) == 3
    assert codes.code_int("") is None
    assert codes.code_int(None) is None
    assert codes.code_int("U") is None


def test_label_lookups():
    assert codes.label(codes.WEATHER, "03") == "Clear"
    assert codes.label(codes.WEATHER, "3") == "Clear"  # same code without the zero
    assert codes.label(codes.DAY_OF_WEEK, 1) == "Sunday"
    assert codes.label(codes.SEVERITY, "1") == "Fatal"
    assert codes.label(codes.WEATHER, "55") is None  # not in the dictionary
    assert codes.label(codes.WEATHER, "") is None


def test_every_county_is_there():
    assert sorted(codes.COUNTY) == list(range(1, 68))
    assert codes.COUNTY[67] == "Philadelphia"


def test_municipalities_loaded_from_dictionary():
    assert len(codes.MUNICIPALITY) == 2584
    assert codes.MUNICIPALITY[2301] == "Pittsburgh City"  # data writes it "2301", dictionary "02301"
    assert codes.MUNICIPALITY[67301] == "Philadelphia City"


def test_every_severity_has_plain_words():
    assert codes.SEVERITY.keys() == codes.SEVERITY_PLAIN.keys()
