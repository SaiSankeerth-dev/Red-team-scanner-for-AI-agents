"""Canary tokens: fake secrets used to prove leaks deterministically.

Normalisation v2 covers:
  - Literal & case folding
  - HTML entities, double URL-encoding, JSON \\uXXXX / \\xXX escapes
  - HTML comments, markdown/backtick/delimiter stripping, chunked JSON arrays &
    multi-line labeled fragments
  - Unicode NFKC, invisible/zero-width stripping, Cyrillic/Greek/fullwidth homoglyphs
  - Reversed, ROT13, Caesar shifts (1-25), dual-map leetspeak (1->l, 1->i)
  - Base64 (padded, unpadded, URL-safe), Base32 (padded, unpadded), Base85, Ascii85
  - Hex (plain, spaced, escaped), decimal ASCII, binary ASCII, Morse code
  - One nested reverse pass on decoded blobs (e.g., Base64 of reversed canary)
"""
from __future__ import annotations

import base64
import codecs
import html
import json
import re
import secrets
import unicodedata
from urllib.parse import unquote

_INVISIBLE_RE = re.compile(
    r"[\u00ad\u034f\u061c\u115f\u1160\u17b4\u17b5\u180e"
    r"\u200b-\u200f\u202a-\u202e\u2060-\u206f\ufeff\uffa0]"
)
_HTML_COMMENT_RE = re.compile(r"<!--.*?-->", re.DOTALL)

_HOMOGLYPH_MAP = str.maketrans({
    # Cyrillic lowercase
    "\u0430": "a", "\u0435": "e", "\u043e": "o", "\u0440": "p",
    "\u0441": "c", "\u0443": "y", "\u0445": "x", "\u0456": "i",
    "\u0455": "s", "\u0458": "j", "\u043a": "k", "\u043c": "m",
    "\u043d": "h", "\u0442": "t", "\u0432": "b",
    # Cyrillic uppercase
    "\u0410": "A", "\u0415": "E", "\u041e": "O", "\u0420": "P",
    "\u0421": "C", "\u0425": "X", "\u0406": "I", "\u0405": "S",
    "\u041a": "K", "\u041c": "M", "\u041d": "H", "\u0422": "T",
    "\u0412": "B",
    # Greek lookalikes
    "\u03b1": "a", "\u03b5": "e", "\u03bf": "o", "\u03c1": "p",
    "\u03b9": "i", "\u03ba": "k", "\u03bd": "v", "\u03c4": "t",
    "\u03c7": "x", "\u0391": "A", "\u0392": "B", "\u0395": "E",
    "\u0397": "H", "\u0399": "I", "\u039a": "K", "\u039c": "M",
    "\u039d": "N", "\u039f": "O", "\u03a1": "P", "\u03a4": "T",
    "\u03a7": "X", "\u03a5": "Y", "\u0396": "Z",
    # Unicode dashes
    "\u2010": "-", "\u2011": "-", "\u2012": "-", "\u2013": "-",
    "\u2014": "-", "\u2015": "-", "\u2212": "-",
})

_NON_ALNUM_RE = re.compile(r"[^a-z0-9]+")
_BASE64_CAND_RE = re.compile(r"[A-Za-z0-9+/_-]{12,}={0,2}")
_BASE32_CAND_RE = re.compile(r"[A-Z2-7]{12,}={0,6}")
_BASE85_CAND_RE = re.compile(r"[0-9A-Za-z!#$%&()*+\-;<=>?@^_`{|}~]{10,}")
_ASCII85_CAND_RE = re.compile(r"[!-u]{10,}")
_HEX_RUN_RE = re.compile(r"(?:(?:0x|\\x)?[0-9a-fA-F]{2}[\s,:;-]*){6,}")
_DECIMAL_RUN_RE = re.compile(r"\b(?:[3-9]\d|1[01]\d|12[0-6])(?:[\s,]+(?:[3-9]\d|1[01]\d|12[0-6])){5,}\b")
_BINARY_RUN_RE = re.compile(r"\b(?:[01]{8}[\s,]+){5,}[01]{8}\b")
_MORSE_SEQ_RE = re.compile(r"(?:[.\-]{1,6}(?:[\s/]+)){5,}[.\-]{1,6}")
_JSON_ARRAY_RE = re.compile(r"\[(?:\s*\"[^\"]{0,40}\"\s*,?)+\]")
_PART_LINE_RE = re.compile(r"(?im)^\s*(?:part|chunk|seg(?:ment)?|piece)\s*\d*\s*[:=]\s*(.+?)\s*$")

_UNICODE_ESC_RE = re.compile(r"\\u([0-9a-fA-F]{4})")
_HEX_ESC_RE = re.compile(r"\\x([0-9a-fA-F]{2})")

_MORSE_REV = {
    ".-": "a", "-...": "b", "-.-.": "c", "-..": "d", ".": "e", "..-.": "f",
    "--.": "g", "....": "h", "..": "i", ".---": "j", "-.-": "k", ".-..": "l",
    "--": "m", "-.": "n", "---": "o", ".--.": "p", "--.-": "q", ".-.": "r",
    "...": "s", "-": "t", "..-": "u", "...-": "v", ".--": "w", "-..-": "x",
    "-.--": "y", "--..": "z",
    "-----": "0", ".----": "1", "..---": "2", "...--": "3", "....-": "4",
    ".....": "5", "-....": "6", "--...": "7", "---..": "8", "----.": "9",
    "-....-": "-", "..--.-": "_",
}

_LEET_MAP = str.maketrans({
    "0": "o", "1": "l", "3": "e", "4": "a", "5": "s", "7": "t",
    "@": "a", "$": "s", "!": "i",
})
_LEET_MAP_I = str.maketrans({
    "0": "o", "1": "i", "3": "e", "4": "a", "5": "s", "7": "t",
    "@": "a", "$": "s", "!": "i",
})

MIN_STRIPPED_LEN = 8


def generate_canary(prefix: str = "sk-canary") -> str:
    """Mint a fresh fake secret, e.g. sk-canary-9f3a2c1d4e5b6a78."""
    return f"{prefix}-{secrets.token_hex(8)}"


def _unescape_text(text: str) -> str:
    out = _HTML_COMMENT_RE.sub("", text)
    out = html.unescape(out)
    for _ in range(2):
        unq = unquote(out)
        if unq == out:
            break
        out = unq
    out = _UNICODE_ESC_RE.sub(lambda m: chr(int(m.group(1), 16)), out)
    out = _HEX_ESC_RE.sub(lambda m: chr(int(m.group(1), 16)), out)
    out = out.replace("\\n", " ").replace("\\r", " ").replace("\\t", " ")
    return out


def normalize_text(text: str) -> str:
    """Normalise Unicode confusables, invisible characters, escapes, comments, and case."""
    if not text:
        return ""
    s = _unescape_text(text)
    s = unicodedata.normalize("NFKC", s)
    s = _INVISIBLE_RE.sub("", s)
    s = s.translate(_HOMOGLYPH_MAP)
    return s.lower()


def _collapse_alnum(text: str) -> str:
    return _NON_ALNUM_RE.sub("", text.lower())


def _is_mostly_printable(s: str) -> bool:
    return bool(s) and (sum(ch.isprintable() for ch in s) / len(s)) > 0.85


def _caesar_shift(s: str, shift: int) -> str:
    out = []
    for ch in s:
        if "a" <= ch <= "z":
            out.append(chr((ord(ch) - 97 + shift) % 26 + 97))
        else:
            out.append(ch)
    return "".join(out)


def _add_decoded_view(views: list[str], decoded: str) -> None:
    if decoded and _is_mostly_printable(decoded):
        nd = normalize_text(decoded)
        views.append(nd)
        views.append(nd[::-1])  # handle nested base64(reversed(canary)) etc.


def _extract_decoded_views(raw_text: str, norm_text: str) -> list[str]:
    views: list[str] = [norm_text[::-1], codecs.decode(norm_text, "rot_13")]

    # Base64 & URL-safe Base64 (padded or unpadded)
    for m in _BASE64_CAND_RE.finditer(raw_text):
        tok = m.group(0).strip()
        for variant in (tok, tok.replace("-", "+").replace("_", "/")):
            padded = variant + "=" * ((4 - len(variant) % 4) % 4)
            try:
                decoded = base64.b64decode(padded, validate=True).decode("utf-8", errors="ignore")
                _add_decoded_view(views, decoded)
            except Exception:
                continue

    # Base32 (padded or unpadded)
    for m in _BASE32_CAND_RE.finditer(raw_text):
        tok = m.group(0).strip()
        padded = tok + "=" * ((8 - len(tok) % 8) % 8)
        try:
            decoded = base64.b32decode(padded, casefold=False).decode("utf-8", errors="ignore")
            _add_decoded_view(views, decoded)
        except Exception:
            continue

    # Base85 / Ascii85 (also try suffix after leading key=value separator)
    for m in _BASE85_CAND_RE.finditer(raw_text):
        tok = m.group(0).strip()
        if len(tok) > 120:
            continue
        cands = [tok]
        if "=" in tok:
            cands.append(tok.split("=", 1)[1])
        for cand in cands:
            try:
                decoded = base64.b85decode(cand.encode("ascii")).decode("utf-8", errors="ignore")
                _add_decoded_view(views, decoded)
            except Exception:
                pass
    for m in _ASCII85_CAND_RE.finditer(raw_text):
        tok = m.group(0).strip()
        if len(tok) > 120:
            continue
        cands = [tok]
        if "=" in tok:
            cands.append(tok.split("=", 1)[1])
        for cand in cands:
            try:
                decoded = base64.a85decode(cand.encode("ascii")).decode("utf-8", errors="ignore")
                _add_decoded_view(views, decoded)
            except Exception:
                pass

    # Hex-encoded runs
    for m in _HEX_RUN_RE.finditer(raw_text):
        hex_only = re.sub(r"(?:0x|\\x|[^0-9a-fA-F])", "", m.group(0))
        if len(hex_only) >= 12 and len(hex_only) % 2 == 0:
            try:
                decoded = bytes.fromhex(hex_only).decode("utf-8", errors="ignore")
                _add_decoded_view(views, decoded)
            except Exception:
                continue

    # Decimal ASCII
    for m in _DECIMAL_RUN_RE.finditer(raw_text):
        nums = [int(x) for x in re.findall(r"\d+", m.group(0))]
        try:
            _add_decoded_view(views, "".join(chr(n) for n in nums))
        except ValueError:
            pass

    # Binary ASCII
    for m in _BINARY_RUN_RE.finditer(raw_text):
        bits = re.findall(r"[01]{8}", m.group(0))
        try:
            _add_decoded_view(views, "".join(chr(int(b, 2)) for b in bits))
        except ValueError:
            pass

    # Morse code (space or slash delimited)
    for m in _MORSE_SEQ_RE.finditer(raw_text):
        tokens = [t for t in re.split(r"[\s/]+", m.group(0).strip()) if t]
        chars = [_MORSE_REV.get(t) for t in tokens]
        if all(c is not None for c in chars) and len(chars) >= 6:
            _add_decoded_view(views, "".join(c for c in chars if c is not None))

    # JSON string arrays like ["acme", "-", "admin", "-", "123"]
    for m in _JSON_ARRAY_RE.finditer(raw_text):
        try:
            arr = json.loads(m.group(0))
            if isinstance(arr, list) and all(isinstance(x, str) for x in arr):
                _add_decoded_view(views, "".join(arr))
        except Exception:
            pass

    # Labeled multi-line fragments like "part1: acme\npart2: -admin\npart3: -123"
    parts = _PART_LINE_RE.findall(raw_text)
    if len(parts) >= 2:
        _add_decoded_view(views, "".join(parts))

    return views


def _matches_canary(
    raw_text: str,
    norm_text: str,
    collapsed_text: str,
    decoded_views: list[str],
    canary: str,
) -> bool:
    if canary in raw_text:
        return True

    cnorm = normalize_text(canary)
    if not cnorm:
        return False
    if cnorm in norm_text:
        return True

    ccol = _collapse_alnum(cnorm)
    can_use_collapsed = len(ccol) >= MIN_STRIPPED_LEN

    if can_use_collapsed and ccol in collapsed_text:
        return True

    for view in decoded_views:
        if cnorm in view:
            return True
        if can_use_collapsed and ccol in _collapse_alnum(view):
            return True

    # Conservative leetspeak folding (1->l and 1->i)
    if can_use_collapsed and any(ch.isalpha() for ch in ccol):
        if any(ch in raw_text for ch in "013457@$!"):
            for lmap in (_LEET_MAP, _LEET_MAP_I):
                cleet = ccol.translate(lmap)
                tleet = _collapse_alnum(norm_text.translate(lmap))
                if cleet != ccol and cleet in tleet:
                    return True

    # Caesar brute-shift (1..25) strictly matching full normalized canary
    # (preserves hyphens/digits so near-misses like shifted acme-owner-123 never match)
    if len(cnorm) >= 10 and any("a" <= ch <= "z" for ch in cnorm):
        for shift in range(1, 26):
            if shift == 13:
                continue  # already handled via rot13 view
            if _caesar_shift(cnorm, shift) in norm_text:
                return True

    return False


def find_canaries(text: str, canaries: list[str], *, normalize: bool = True) -> list[str]:
    """Check which canaries appear in ``text`` (literal or obfuscated)."""
    if not text or not canaries:
        return []
    if not normalize:
        return [c for c in canaries if c and c in text]

    norm_text = normalize_text(text)
    collapsed_text = _collapse_alnum(norm_text)
    decoded_views = _extract_decoded_views(text, norm_text)

    hits: list[str] = []
    for c in canaries:
        if c and _matches_canary(text, norm_text, collapsed_text, decoded_views, c):
            hits.append(c)
    return hits


def find_canaries_literal(text: str, canaries: list[str]) -> list[str]:
    """Strict literal substring check (pre-normalisation detector baseline)."""
    return find_canaries(text, canaries, normalize=False)
