"""Strict loader for the small YAML subset used by the files in this repository.

The prescribed test command (``uv run --with pytest pytest integrations -q``) installs no
YAML library, so tests parse YAML with PyYAML when it is importable and with this loader
otherwise. This loader accepts only the constructs our files use (nested mappings, block
lists of scalars and of mappings, inline lists, inline empty collections, quoted and plain
scalars, comments) and raises on anything else, so a syntax error cannot pass silently.
"""

from __future__ import annotations

import json
import re

_KEY = re.compile(r"^[A-Za-z0-9_-]+$")
_INT = re.compile(r"^-?\d+$")
_FLOAT = re.compile(r"^-?\d+\.\d+$")


class MiniYamlError(ValueError):
    pass


def _error(lineno: int, message: str) -> MiniYamlError:
    return MiniYamlError(f"line {lineno}: {message}")


def _strip_comment(text: str, lineno: int) -> str:
    quote = ""
    escaped = False
    for index, char in enumerate(text):
        if quote:
            if escaped:
                escaped = False
            elif char == "\\" and quote == '"':
                escaped = True
            elif char == quote:
                quote = ""
        elif char in "\"'":
            quote = char
        elif char == "#" and (index == 0 or text[index - 1] == " "):
            return text[:index].rstrip()
    if quote:
        raise _error(lineno, "unterminated quoted string")
    return text.rstrip()


def _split_inline(text: str, lineno: int) -> list[str]:
    parts: list[str] = []
    current: list[str] = []
    quote = ""
    escaped = False
    depth = 0
    for char in text:
        if quote:
            current.append(char)
            if escaped:
                escaped = False
            elif char == "\\" and quote == '"':
                escaped = True
            elif char == quote:
                quote = ""
            continue
        if char in "\"'":
            quote = char
            current.append(char)
        elif char in "[{":
            depth += 1
            current.append(char)
        elif char in "]}":
            depth -= 1
            current.append(char)
        elif char == "," and depth == 0:
            parts.append("".join(current).strip())
            current = []
        else:
            current.append(char)
    if quote:
        raise _error(lineno, "unterminated quoted string")
    if depth != 0:
        raise _error(lineno, "unbalanced brackets")
    parts.append("".join(current).strip())
    if parts and parts[-1] == "":
        parts.pop()
    if any(part == "" for part in parts):
        raise _error(lineno, "empty item in inline list")
    return parts


def _scalar(text: str, lineno: int) -> object:
    text = _strip_comment(text, lineno).strip()
    if text == "":
        return None
    if text.startswith('"'):
        if len(text) < 2 or not text.endswith('"'):
            raise _error(lineno, "unterminated double-quoted string")
        try:
            value = json.loads(text)
        except json.JSONDecodeError as exc:
            raise _error(lineno, f"bad double-quoted string: {exc}") from exc
        if not isinstance(value, str):
            raise _error(lineno, "double-quoted value must be a string")
        return value
    if text.startswith("'"):
        if len(text) < 2 or not text.endswith("'"):
            raise _error(lineno, "unterminated single-quoted string")
        return text[1:-1].replace("''", "'")
    if text.startswith("["):
        if not text.endswith("]"):
            raise _error(lineno, "unterminated inline list")
        inner = text[1:-1].strip()
        if inner == "":
            return []
        return [_scalar(part, lineno) for part in _split_inline(inner, lineno)]
    if text.startswith("{"):
        if text != "{}":
            raise _error(lineno, "only the empty inline mapping {} is supported")
        return {}
    if text in ("true", "false"):
        return text == "true"
    if text in ("null", "~"):
        return None
    if _INT.fullmatch(text):
        return int(text)
    if _FLOAT.fullmatch(text):
        return float(text)
    if text[0] in "&*!|>%@`" or ": " in text or text.endswith(":"):
        raise _error(lineno, f"unsupported plain scalar: {text!r}")
    return text


def _tokens(text: str) -> list[tuple[int, int, str]]:
    lines: list[tuple[int, int, str]] = []
    for lineno, raw in enumerate(text.lstrip("\ufeff").splitlines(), start=1):
        raw = raw.rstrip("\r")
        stripped = raw.lstrip(" ")
        if stripped == "" or stripped.startswith("#"):
            continue
        if stripped[0] == "\t" or "\t" in raw[: len(raw) - len(stripped)]:
            raise _error(lineno, "tabs are not allowed in indentation")
        indent = len(raw) - len(stripped)
        lines.append((lineno, indent, stripped.rstrip()))
    return lines


def _is_mapping_item(text: str) -> bool:
    if text[0] in "\"'[{" or not (": " in text or text.endswith(":")):
        return False
    return _KEY.fullmatch(text.partition(":")[0].strip()) is not None


def _sequence(lines: list[tuple[int, int, str]], index: int,
              indent: int) -> tuple[list[object], int]:
    items: list[object] = []
    while index < len(lines):
        lineno, current_indent, content = lines[index]
        if current_indent != indent or not (content == "-" or content.startswith("- ")):
            break
        rest = content[1:].strip()
        if not rest or rest.startswith("#"):
            index += 1
            if index < len(lines) and lines[index][1] > indent:
                item, index = _block(lines, index, lines[index][1])
            else:
                item = None
        elif _is_mapping_item(rest):
            key_indent = indent + content.index(rest)
            lines[index] = (lineno, key_indent, rest)
            item, index = _mapping(lines, index, key_indent)
        else:
            index += 1
            item = _scalar(rest, lineno)
            if index < len(lines) and lines[index][1] > indent:
                raise _error(lines[index][0], "unexpected indentation after list item")
        items.append(item)
    return items, index


def _mapping(lines: list[tuple[int, int, str]], index: int,
             indent: int) -> tuple[dict[str, object], int]:
    result: dict[str, object] = {}
    while index < len(lines):
        lineno, current_indent, content = lines[index]
        if current_indent != indent or content == "-" or content.startswith("- "):
            break
        key, separator, rest = content.partition(":")
        if not separator:
            raise _error(lineno, f"expected 'key: value', got {content!r}")
        key = key.strip()
        if not _KEY.fullmatch(key):
            raise _error(lineno, f"unsupported key {key!r}")
        if key in result:
            raise _error(lineno, f"duplicate key {key!r}")
        rest = rest.strip()
        index += 1
        if rest and not rest.startswith("#"):
            result[key] = _scalar(rest, lineno)
            if index < len(lines) and lines[index][1] > indent:
                raise _error(lines[index][0], "unexpected indentation after scalar value")
        elif index < len(lines) and lines[index][1] > indent:
            result[key], index = _block(lines, index, lines[index][1])
        elif index < len(lines) and lines[index][1] == indent and (
                lines[index][2] == "-" or lines[index][2].startswith("- ")):
            result[key], index = _sequence(lines, index, indent)
        else:
            result[key] = None
    return result, index


def _block(lines: list[tuple[int, int, str]], index: int, indent: int) -> tuple[object, int]:
    content = lines[index][2]
    if content == "-" or content.startswith("- "):
        return _sequence(lines, index, indent)
    return _mapping(lines, index, indent)


def loads(text: str) -> object:
    lines = _tokens(text)
    if not lines:
        return None
    value, index = _block(lines, 0, lines[0][1])
    if index != len(lines):
        lineno, indent, _content = lines[index]
        raise _error(lineno, f"unexpected indentation {indent}")
    return value
