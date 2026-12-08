# SPDX-License-Identifier: AGPL-3.0-only
# Werkstatt – © 2026 Jools – https://kjojo.de
# GNU AGPL v3 with additional terms under section 7, see LICENSE
"""Addresses as the browser reads them (WHATWG URL standard, UTS 46 hosts).

The publication check and "publish used media only" decide with this reading
which file of which website an address on a page names. A reading looser or
stricter than the browser's published a private file or left out a used one.
"""
from __future__ import annotations

import ipaddress
import re
import unicodedata

# What the URL parser drops at both ends of an address: controls and the blank.
URL_EDGE = ''.join(map(chr, range(0x21)))

_URL_SCHEME_RE = re.compile('([a-zA-Z][a-zA-Z0-9+.-]*):')
# The schemes the URL standard calls special, with their default ports; file has none.
_SPECIAL_PORTS = {'http': 80, 'https': 443, 'ftp': 21, 'ws': 80, 'wss': 443}
_FORBIDDEN_HOST_RE = re.compile('[\\x00-\\x20#%/:<>?@\\[\\\\\\]^|\\x7f]')
# A host of an address of another kind (foo://host/) may hold "%".
_FORBIDDEN_OPAQUE_HOST_RE = re.compile('[\\x00\\t\\n\\r #/:<>?@\\[\\\\\\]^|]')

# UTS 46 as the browser applies it to a host: the characters it maps to
# nothing, those it refuses beyond the unassigned, private and control ones,
# and the four it keeps as they are (no "transitional" processing): ß, ς and
# the two joiners. Python's "idna" codec (IDNA 2003) made straße.test the
# host strasse.test, to the browser another website, and published the
# private file of strasse.test a link to straße.test named (PE-1). Read
# against Chrome code point by code point (belege-fs/nachstellung).
_IDNA_IGNORED_RE = re.compile('[\u00ad\u034f\u115f\u1160\u17b4\u17b5\u180b-\u180f\u200b\u2060-\u2064\u206a-\u206f\u3164\ufe00-\ufe0f\ufeff\uffa0\U0001bca0-\U0001bca3\U0001d173-\U0001d17a\U000e0100-\U000e01ef]')
_IDNA_DISALLOWED_RE = re.compile('[\u1680\u2ff0-\u2fff\u31ef\ufffc\ufffd]')
_IDNA_KEPT = '\u00df\u03c2\u200c\u200d'
_LABEL_DOTS = '.\u3002\uff0e\uff61'
_LABEL_DOTS_RE = re.compile('[\u3002\uff0e\uff61]')
_BIDI_RTL = {'R', 'AL', 'AN'}

def _idna_map(text: str) -> str | None:
    """``text`` mapped as UTS 46 maps a host, None for a character it refuses."""
    out: list[str] = []
    for char in text:
        if char in _IDNA_KEPT:
            out.append(char)
            continue
        if _IDNA_IGNORED_RE.match(char):
            continue
        if unicodedata.category(char) in {'Cn', 'Co', 'Cs', 'Cc', 'Cf', 'Zl', 'Zp'} or _IDNA_DISALLOWED_RE.match(char):
            return None
        # The capital ẞ is ß there, not "ss".
        one = 'ß' if char == 'ẞ' else unicodedata.normalize('NFKC', unicodedata.normalize('NFKC', char).casefold())
        # A character that would bring a dot along (⒈, ․, ㏂) is refused.
        if char not in _LABEL_DOTS and ('.' in one or _LABEL_DOTS_RE.search(one)):
            return None
        out.append(one)
    return _LABEL_DOTS_RE.sub('.', unicodedata.normalize('NFC', ''.join(out)))

def _idna_label_ok(label: str) -> bool:
    """No mark at the start; a joiner only after a virama (others: refused, to be safe)."""
    if label and unicodedata.category(label[0]).startswith('M'):
        return False
    return all(char not in '\u200c\u200d' or index and unicodedata.combining(label[index - 1]) == 9 for index, char in enumerate(label))

def _idna_bidi_ok(labels: list[str]) -> bool:
    """The rules for right-to-left labels (RFC 5893), for a name that has one."""
    if not any(unicodedata.bidirectional(char) in _BIDI_RTL for label in labels for char in label):
        return True
    for label in labels:
        if not label:
            continue
        kinds = [unicodedata.bidirectional(char) for char in label]
        last = next((kind for kind in reversed(kinds) if kind != 'NSM'), '')
        if kinds[0] in {'R', 'AL'}:
            if any(kind not in {'R', 'AL', 'AN', 'EN', 'ES', 'CS', 'ET', 'ON', 'BN', 'NSM'} for kind in kinds) or last not in {'R', 'AL', 'EN', 'AN'} or {'EN', 'AN'} <= set(kinds):
                return False
        elif kinds[0] == 'L':
            if any(kind not in {'L', 'EN', 'ES', 'CS', 'ET', 'ON', 'BN', 'NSM'} for kind in kinds) or last not in {'L', 'EN'}:
                return False
        else:
            return False
    return True

def domain_to_ascii(host: str) -> str | None:
    """A host name as the browser writes it: lower case, Punycode for the
    labels that are not ASCII; None for one it refuses. An "xn--" label must
    be Punycode of a valid label."""
    if host.isascii() and not re.search('(?:^|\\.)xn--', host, re.I):
        return host.lower()
    mapped = _idna_map(host)
    if mapped is None:
        return None
    labels: list[str] = []
    for label in mapped.split('.'):
        if label.startswith('xn--'):
            try:
                decoded = label[4:].encode('ascii').decode('punycode')
            except (UnicodeError, ValueError):
                return None
            if not decoded or decoded.isascii() or _idna_map(decoded) != decoded:
                return None
            label = decoded
        labels.append(label)
    if not all(_idna_label_ok(label) for label in labels) or not _idna_bidi_ok(labels):
        return None
    try:
        return '.'.join(label if label.isascii() else 'xn--' + label.encode('punycode').decode('ascii') for label in labels)
    except UnicodeError:
        return None

def browser_resolve(value: str, base: str) -> str | None:
    """``value`` read against the address ``base`` the way the URL standard
    reads it, as far as it decides which file of which website is meant:
    'http(s)://host[:port]/path?query#fragment' with the dot segments
    applied and the escapes left as written; 'scheme:…' for an address of
    another kind (no file of a website); None for one that is no address.
    Controls and blanks at the ends and tabs and line breaks inside drop
    out; for a special scheme a backslash is a slash, and any number of
    slashes may stand before the host. An address of another kind is one
    only with a host and port the standard reads: ftp://cdn.example:bad/
    and file://[x are none, and a base like them counts as none (PE-4)."""
    value = re.sub('[\\t\\n\\r]', '', str(value or '').strip(URL_EDGE))
    base_scheme = base.split(':', 1)[0].lower() if base else ''
    scheme_match = _URL_SCHEME_RE.match(value)
    if scheme_match:
        scheme = scheme_match.group(1).lower()
        rest = value[scheme_match.end():]
        if scheme == 'file':
            return _file_address(rest)
        if scheme not in _SPECIAL_PORTS:
            return _opaque_address(scheme, rest)
        if scheme != base_scheme:
            return _http_address(scheme, rest.lstrip('/\\'))
        # The scheme of the base: the rest is read like a relative address.
        value = rest
    if base_scheme not in _SPECIAL_PORTS:
        # Below a base of another kind (file:, mailto:) a relative address is
        # none of a website; without a base it is none at all.
        return f'{base_scheme}:' if base_scheme else None
    authority_and_rest = base.split(':', 1)[1][2:]
    authority = re.match('[^/?#]*', authority_and_rest).group(0)
    base_rest = authority_and_rest[len(authority):]
    base_path = re.match('[^?#]*', base_rest).group(0) or '/'
    if value[:2] in {'//', '\\\\', '/\\', '\\/'}:
        return _http_address(base_scheme, value.lstrip('/\\'))
    if value[:1] in {'/', '\\'}:
        return _http_address(base_scheme, authority + value)
    if value[:1] == '?':
        return _http_address(base_scheme, authority + base_path + value)
    if value[:1] == '#' or not value:
        return _http_address(base_scheme, authority + re.match('[^#]*', base_rest).group(0) + value)
    return _http_address(base_scheme, authority + base_path[:base_path.rfind('/') + 1] + value)

def _special_host(text: str) -> str | None:
    """The host of a special address as the browser writes it, or None:
    escapes read, UTS 46 applied (PE-1), no forbidden character, an IPv6
    host in brackets and a number as an IPv4 address."""
    from urllib.parse import unquote
    if text.startswith('['):
        if not text.endswith(']') or '%' in text:
            return None
        try:
            return '[' + ipaddress.IPv6Address(text[1:-1]).compressed + ']'
        except ValueError:
            return None
    try:
        host = domain_to_ascii(unquote(text, errors='strict'))
    except (UnicodeError, ValueError):
        return None
    if not host or _FORBIDDEN_HOST_RE.search(host):
        return None
    return _ipv4_host(host)

def _split_host_port(authority: str) -> tuple[str, str] | None:
    host_port = authority.rpartition('@')[2]
    if host_port.startswith('['):
        end = host_port.find(']')
        if end < 0:
            return None
        port_text = host_port[end + 1:]
        if port_text and not port_text.startswith(':'):
            return None
        return (host_port[:end + 1], port_text[1:])
    host, _colon, port = host_port.partition(':')
    return (host, port)

def _valid_port(port: str) -> bool:
    # Leading zeros count for nothing: 5000 zeros and 80 are port 80. A
    # number of thousands of digits stopped the build (PF-5b).
    digits = port.lstrip('0')
    return not port or port.isascii() and port.isdigit() and len(digits) <= 5 and int(digits or '0') <= 65535

def _http_address(scheme: str, text: str) -> str | None:
    """'scheme://host[:port]/path…' of ``text`` (host, then path, query and
    fragment) for a special scheme, or None when its host or port is none:
    a host must not be empty or hold a forbidden character after its escapes
    are read, an IPv6 host must be one; a port is digits up to 65535."""
    authority = re.match('[^/\\\\?#]*', text).group(0)
    rest = text[len(authority):]
    parts = _split_host_port(authority)
    if parts is None:
        return None
    host = _special_host(parts[0])
    port = parts[1]
    if host is None or not _valid_port(port):
        return None
    port = '' if not port or int(port.lstrip('0') or '0') == _SPECIAL_PORTS[scheme] else f':{int(port.lstrip("0") or "0")}'
    path = re.match('[^?#]*', rest).group(0)
    tail = rest[len(path):]
    segments: list[str] = []
    parts_of_path = path.replace('\\', '/').split('/')[1:]
    for index, segment in enumerate(parts_of_path):
        last = index == len(parts_of_path) - 1
        lowered = segment.lower()
        if lowered in {'..', '.%2e', '%2e.', '%2e%2e'}:
            if segments:
                segments.pop()
            if last:
                segments.append('')
        elif lowered in {'.', '%2e'}:
            if last:
                segments.append('')
        else:
            segments.append(segment)
    return f'{scheme}://{host}{port}/' + '/'.join(segments) + tail

def _file_address(rest: str) -> str | None:
    """A file: address, or None when its host is none (file://[x, file://a:1)."""
    text = rest.replace('\\', '/')
    if text.startswith('//'):
        host = re.match('[^/?#]*', text[2:]).group(0)
        if host and not re.fullmatch('[a-zA-Z][:|]', host) and _special_host(host) is None:
            return None
    return 'file:' + rest

def _opaque_address(scheme: str, rest: str) -> str | None:
    """An address of another kind (mailto:, foo://host/), or None when it
    has a host the standard does not read: a forbidden character, an IPv6
    host that is none, a port that is no number up to 65535."""
    if rest.startswith('//'):
        parts = _split_host_port(re.match('[^/?#]*', rest[2:]).group(0))
        if parts is None or not _valid_port(parts[1]):
            return None
        host = parts[0]
        if host.startswith('['):
            try:
                ipaddress.IPv6Address(host[1:-1])
            except ValueError:
                return None
            if '%' in host:
                return None
        elif _FORBIDDEN_OPAQUE_HOST_RE.search(host):
            return None
    return f'{scheme}:{rest}'

def _ipv4_host(host: str) -> str | None:
    """A host whose last label is a number is an IPv4 address (0x7f.1 too),
    or no host at all. A leading 0 makes a number octal: 011 is 9, and 09
    is no number, no host (PE-2)."""
    labels = host.split('.')
    if labels[-1] == '' and len(labels) > 1:
        labels.pop()
    last = labels[-1]
    if not (last.isdigit() and last.isascii()) and not re.fullmatch('0[xX][0-9a-fA-F]*', last):
        return host
    numbers: list[int] = []
    for label in labels:
        if re.fullmatch('0[xX][0-9a-fA-F]*', label):
            numbers.append(int(label[2:] or '0', 16))
        elif re.fullmatch('0[0-7]+', label):
            numbers.append(int(label, 8))
        elif re.fullmatch('0|[1-9][0-9]*', label):
            # More than 12 digits is past any address; int() of thousands stopped the build (PF-5b).
            if len(label) > 12:
                return None
            numbers.append(int(label))
        else:
            return None
    if len(numbers) > 4 or any(number > 255 for number in numbers[:-1]) or numbers[-1] >= 256 ** (5 - len(numbers)):
        return None
    value = numbers[-1] + sum(number * 256 ** (3 - index) for index, number in enumerate(numbers[:-1]))
    return str(ipaddress.IPv4Address(value))
