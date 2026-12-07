"""Valve's text KeyValues format (libraryfolders.vdf, appmanifest_*.acf) as nested dicts."""

import re

VdfNode = dict[str, "str | VdfNode"]

_TOKEN = re.compile(
    r'\s+|//[^\n]*'
    r'|"(?P<quoted>(?:[^"\\]|\\.)*)"'
    r'|(?P<brace>[{}])'
    r'|(?P<bare>[^\s{}"]+)'
)
_ESCAPED = re.compile(r"\\(.)")


def parse_vdf(text: str) -> VdfNode:
    root: VdfNode = {}
    stack = [root]
    key: str | None = None
    for token in _TOKEN.finditer(text):
        if token["brace"] == "{":
            if key is None:
                raise ValueError("a block without a key")
            child: VdfNode = {}
            stack[-1][key] = child
            stack.append(child)
            key = None
        elif token["brace"] == "}":
            if len(stack) == 1:
                raise ValueError("an unopened block closed")
            stack.pop()
        else:
            word = _word(token)
            if word is None:
                continue
            if key is None:
                key = word
            else:
                stack[-1][key] = word
                key = None
    return root


def _word(token: re.Match[str]) -> str | None:
    if token["quoted"] is not None:
        return _ESCAPED.sub(r"\1", token["quoted"])
    return token["bare"]
