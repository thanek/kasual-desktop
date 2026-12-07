import pytest

from infrastructure.common.catalog.vdf import parse_vdf


def test_nested_blocks_become_nested_dicts():
    text = '"AppState"\n{\n\t"appid"\t\t"42"\n\t"InstalledDepots"\n\t{\n\t\t"1"\t{ "size" "7" }\n\t}\n}\n'
    assert parse_vdf(text) == {"AppState": {"appid": "42", "InstalledDepots": {"1": {"size": "7"}}}}


def test_escaped_quotes_and_backslashes_are_unescaped():
    assert parse_vdf(r'"path" "C:\\Games \"Steam\""') == {"path": 'C:\\Games "Steam"'}


def test_line_comments_and_bare_words_are_understood():
    assert parse_vdf('// header\nkey value // trailing\n') == {"key": "value"}


def test_an_empty_value_is_kept():
    assert parse_vdf('"label" ""') == {"label": ""}


@pytest.mark.parametrize("text", ['{ "a" "b" }', '"a" { }  }'])
def test_unbalanced_blocks_are_rejected(text):
    with pytest.raises(ValueError):
        parse_vdf(text)
