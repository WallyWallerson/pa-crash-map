"""Tests for matching Census towns to PennDOT town codes (pipeline/places.py)."""

from pipeline.places import match_towns, split_name


def test_split_name_ignores_spelling_differences():
    assert split_name("Mt. Joy Township") == ("mountjoy", "township")
    assert split_name("Black Lick township") == split_name("Blacklick Township")
    assert split_name("EdinBorough Borough") == split_name("Edinboro borough")
    assert split_name("Municipality of Murrysville") == ("murrysville", None)
    assert split_name("Town of Bloomsburg") == split_name("Bloomsburg town")[:1] + (None,)


def test_match_towns_by_county_and_name():
    penndot = {
        40999: "Oil City",               # not a real code: Luzerne (40) has no Oil City in our fake Census list
        60302: "Oil City",               # Venango (60): "Oil City" vs the Census "Oil City city"
        51402: "Milford Borough",        # Pike (51) has a Milford Borough AND a Milford Township:
        51207: "Milford Township",       #   the type word picks the right one
        22301: "Hummelstown Borough",    # no Census row at all: stays unmatched
    }
    census = [
        ("Venango", "Oil City city", "4212100001"),
        ("Pike", "Milford borough", "4210300002"),
        ("Pike", "Milford township", "4210300003"),
        ("Dauphin", "Harrisburg city", "4204300004"),
    ]
    assert match_towns(penndot, census) == {60302: "4212100001", 51402: "4210300002", 51207: "4210300003"}
