"""Testy filtrov — krajina, platené/zadarmo, balíky."""
from src import filter as flt


def test_cz_sk_detection():
    assert flt.is_cz_sk("HBO Czech Republic", "Movies", "HBO.cz@SD")
    assert flt.is_cz_sk("JOJ Šport", "Sports", "JOJSport.sk@HD")
    assert not flt.is_cz_sk("CNN International", "News", "CNN.uk")


def test_free_excluded():
    assert flt.is_free("ČT1", "General", ["čt", "ct1"])
    assert flt.is_free("Markíza", "General", ["markíza"])
    assert not flt.is_free("HBO", "Movies", ["čt", "ct1"])


def test_paid_included():
    assert flt.is_paid("HBO", "Movies", ["hbo"])
    assert flt.is_paid("Filmbox", "Movies", ["filmbox"])
    assert flt.is_paid("Arena Sport 1", "Sports", ["arena", "sport"])
    assert not flt.is_paid("CNN News", "News", ["hbo", "sport"])


def test_bundle():
    assert flt.in_bundle("HBO", "Movies", ["hbo"])
    assert flt.in_bundle("Arena Sport", "Sports", ["sport"])
    assert not flt.in_bundle("HBO", "Movies", ["sport"])
    assert flt.in_bundle("Čokoľvek", "", [])  # prázdne = všetko


def test_key_stable():
    assert flt.channel_key("HBO", "Movies") == flt.channel_key("HBO", "Movies")
    assert flt.channel_key("HBO", "Movies") != flt.channel_key("HBO 2", "Movies")
