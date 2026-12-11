"""Korean search behaviour: finished words, initials, and half-typed syllables."""

from rightbin import hangul


def test_decompose_syllable():
    assert hangul.decompose("페") == ("ㅍ", "ㅔ", "")
    assert hangul.decompose("병") == ("ㅂ", "ㅕ", "ㅇ")


def test_initials_and_flat():
    assert hangul.initials("페트병") == "ㅍㅌㅂ"
    assert hangul.flatten("페") == "ㅍㅔ"
    assert hangul.normalise("  우유팩!! ") == "우유팩"


def test_exact_beats_prefix_beats_contains():
    exact = hangul.score("페트병", "페트병")
    prefix = hangul.score("페트", "페트병")
    contains = hangul.score("트병", "페트병")
    assert exact > prefix > contains > 0


def test_initial_consonants_find_finished_word():
    assert hangul.matches("ㅍㅌㅂ", "페트병")
    assert hangul.matches("ㅇㅇㅍ", "우유팩")


def test_half_typed_syllables_find_item():
    # Someone typing 페트... has composed only 페ㅌ so far.
    assert hangul.matches("ㅍㅔㅌ", "페트병")


def test_latin_alias_matches():
    assert hangul.matches("pet", "생수 페트병", ("pet병",))


def test_unrelated_query_does_not_match():
    assert not hangul.matches("ㄱㄱㄱ", "페트병")
    assert hangul.score("", "페트병") == 0.0
