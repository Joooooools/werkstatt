# SPDX-License-Identifier: AGPL-3.0-only
# Werkstatt – © 2026 Jools – https://kjojo.de
# GNU AGPL v3 with additional terms under section 7, see LICENSE
"""Width and height of the project's pictures, for the images of a text (FD-2, FD-2b).

Without them a feed reader drew every picture across its whole column, as the
size the author chose (small, medium, large) is a class of the website's
stylesheet and the feed leaves classes out: three phone screenshots chosen
"medium" filled 9,000 pixels of a reader. On the website the two numbers give
the picture its place before it has loaded, so the text does not jump.

The numbers are read from the file itself, without any library: PNG, GIF,
JPEG (turned as its EXIF orientation says, as browsers draw it) and WebP. A
picture they cannot be read from with certainty - SVG, AVIF, a WebP or PNG
whose EXIF turns it, a damaged or missing file - gets none, as before.
plausible_image tells an upload whether a file is a whole picture of its kind.
"""
from __future__ import annotations

import struct
import zlib
from contextvars import ContextVar
from pathlib import Path
from typing import Any, Callable

# The widest a size class draws a picture on the website (theme.css).
SIZE_LIMITS = {'small': 320, 'medium': 640, 'large': 960}
# Set while the website is built; the editor's preview has no files to read.
IMAGE_SIZES: ContextVar[Callable[[str], 'tuple[int, int] | None'] | None] = ContextVar('werkstatt_image_sizes', default=None)
_MAX_SIDE = 100_000
_JPEG_SCAN_BYTES = 1024 * 1024


def _exif_turns(tiff: bytes) -> bool | None:
    """Whether an EXIF block turns the picture by a quarter (orientation 5 to
    8), None when the block cannot be read."""
    if len(tiff) < 8 or tiff[:4] not in (b'II*\x00', b'MM\x00*'):
        return None
    order = '<' if tiff[:2] == b'II' else '>'
    offset = struct.unpack(order + 'I', tiff[4:8])[0]
    if offset + 2 > len(tiff):
        return None
    count = struct.unpack(order + 'H', tiff[offset:offset + 2])[0]
    for index in range(count):
        entry = offset + 2 + 12 * index
        if entry + 12 > len(tiff):
            return None
        tag, kind = struct.unpack(order + 'HH', tiff[entry:entry + 4])
        if tag == 0x0112:
            if kind != 3:
                return None
            value = struct.unpack(order + 'H', tiff[entry + 8:entry + 10])[0]
            return value in (5, 6, 7, 8) if 1 <= value <= 8 else None
    return False


def _jpeg_size(handle: Any) -> tuple[int, int] | None:
    data = handle.read(_JPEG_SCAN_BYTES)
    # The first EXIF block before the scan turns the picture, before the frame
    # header or after it; read up to the frame header only, one after it was
    # missed (PN-7). Without a scan there is no picture (PN-11).
    position, turned, size = 2, None, None
    while position + 4 <= len(data):
        if data[position] != 0xFF:
            return None
        marker = data[position + 1]
        if marker == 0xFF:
            position += 1
            continue
        if marker in (0x01, *range(0xD0, 0xD8)):
            position += 2
            continue
        length = struct.unpack('>H', data[position + 2:position + 4])[0]
        segment = data[position + 4:position + 2 + length]
        if length < 2 or len(segment) < length - 2:
            return None
        if marker == 0xE1 and segment.startswith(b'Exif\x00\x00') and turned is None:
            turned = _exif_turns(segment[6:])
            if turned is None:
                return None
        elif marker in (0xC0, 0xC1, 0xC2, 0xC3, 0xC5, 0xC6, 0xC7, 0xC9, 0xCA, 0xCB, 0xCD, 0xCE, 0xCF):
            if len(segment) < 5 or size is not None:
                return None
            size = struct.unpack('>HH', segment[1:5])[::-1]
        elif marker == 0xDA:
            if size is None:
                return None
            return (size[1], size[0]) if turned else size
        position += 2 + length
    return None


def _png_size(handle: Any) -> tuple[int, int] | None:
    head = handle.read(24)
    if len(head) < 24 or head[12:16] != b'IHDR':
        return None
    width, height = struct.unpack('>II', head[16:24])
    handle.seek(8)
    # An eXIf chunk may turn the picture; whether every browser turns a PNG is
    # not certain, so a turned one or one that cannot be read gets no numbers -
    # after the pixels too (PN-7). Every chunk up to IEND is there, with
    # pixels before it: a file cut off is no picture (PN-11).
    end = handle.seek(0, 2)
    handle.seek(8)
    pixels = False
    while True:
        chunk = handle.read(8)
        if len(chunk) < 8:
            return None
        length, kind = struct.unpack('>I4s', chunk)
        if handle.tell() + length + 4 > end:
            return None
        if kind == b'eXIf':
            if length > 1024 * 1024 or _exif_turns(handle.read(length)) is not False:
                return None
            handle.seek(4, 1)
            continue
        if kind == b'IEND':
            return (width, height) if pixels else None
        pixels = pixels or kind == b'IDAT'
        handle.seek(length + 4, 1)


def _webp_size(handle: Any) -> tuple[int, int] | None:
    head = handle.read(30)
    if len(head) < 30 or head[8:12] != b'WEBP':
        return None
    # Every chunk whole, a picture among them: a file cut off or a head alone is no picture (PN-11).
    if not _webp_whole(handle, 8 + int.from_bytes(head[4:8], 'little')):
        return None
    kind = head[12:16]
    if kind == b'VP8 ' and head[23:26] == b'\x9d\x01\x2a':
        width, height = struct.unpack('<HH', head[26:30])
        return (width & 0x3FFF, height & 0x3FFF)
    if kind == b'VP8L' and head[20] == 0x2F:
        bits = int.from_bytes(head[21:25], 'little')
        return (1 + (bits & 0x3FFF), 1 + ((bits >> 14) & 0x3FFF))
    if kind == b'VP8X':
        if head[20] & 0x08 and not _webp_exif_keeps_turn(handle):
            return None  # EXIF that turns the picture or cannot be read: as with a PNG
        return (1 + int.from_bytes(head[24:27], 'little'), 1 + int.from_bytes(head[27:30], 'little'))
    return None


def _webp_whole(handle: Any, riff_end: int) -> bool:
    """Whether every chunk the container announces is in the file, and a
    picture (a still one or a frame) among them with its data: an empty
    one was taken for a picture (T-03, D-06)."""
    if handle.seek(0, 2) < riff_end:
        return False
    position, picture = 12, False
    while position + 8 <= riff_end:
        handle.seek(position)
        kind, length = struct.unpack('<4sI', handle.read(8))
        body = handle.read(min(length, 6))
        position += 8 + length + (length & 1)
        if position - (length & 1) > riff_end:
            return False
        picture = picture or (kind == b'VP8 ' and length >= 10 and body[3:6] == b'\x9d\x01\x2a') or (kind == b'VP8L' and length >= 5 and body[:1] == b'\x2f') or (kind == b'ANMF' and length > 16)
    return picture


def _webp_exif_keeps_turn(handle: Any) -> bool:
    """Whether the EXIF chunk of a WebP leaves the picture as it is."""
    handle.seek(12)
    while True:
        chunk = handle.read(8)
        if len(chunk) < 8:
            return False
        kind, length = struct.unpack('<4sI', chunk)
        if kind == b'EXIF':
            data = handle.read(length) if length <= 1024 * 1024 else b''
            # Some writers put the JPEG marker in front of the TIFF block.
            return _exif_turns(data[6:] if data.startswith(b'Exif\x00\x00') else data) is False
        handle.seek(length + (length & 1), 1)


def pixel_size(path: Path) -> tuple[int, int] | None:
    """Width and height a browser draws the picture in, or None."""
    try:
        with path.open('rb') as handle:
            start = handle.read(12)
            handle.seek(0)
            if start.startswith(b'\x89PNG\r\n\x1a\n'):
                found = _png_size(handle)
            elif start[:6] in (b'GIF87a', b'GIF89a'):
                # The trailer closes a whole GIF; a file cut off is no picture (PN-11).
                found = struct.unpack('<HH', handle.read(13)[6:10])
                handle.seek(-1, 2)
                if handle.read(1) != b';':
                    found = None
            elif start.startswith(b'\xff\xd8'):
                found = _jpeg_size(handle)
            elif start[:4] == b'RIFF' and start[8:12] == b'WEBP':
                found = _webp_size(handle)
            else:
                found = None
    except (OSError, struct.error, IndexError, ValueError):
        return None
    if not found or not all(0 < side <= _MAX_SIDE for side in found):
        return None
    return (int(found[0]), int(found[1]))


def plausible_image(suffix: str, data: Any) -> bool:
    """Whether a file (bytes or a binary file) holds a picture of its kind,
    by walking the outer structure of its format to its end - chunks,
    markers, blocks, boxes, each as long as it says - without decoding a
    pixel. A signature, a header cut off, a frame of header and end around
    no picture data, a file cut off before its end structure were taken
    (WK-02, RN-07, NN-04, T-03, D-06, VA-04, VB-02), and fixed places
    refused the fill bytes a JPEG may hold (D-07). Damage inside the picture
    data is not seen; what follows a JPEG's end (a phone's moving picture)
    is no reason to refuse it."""
    handle = _BytesReader(data) if isinstance(data, (bytes, bytearray)) else data
    walk = {'.png': _png_whole, '.jpg': _jpeg_whole, '.jpeg': _jpeg_whole, '.gif': _gif_whole, '.webp': _webp_picture, '.avif': _avif_whole}.get(suffix)
    try:
        size = handle.seek(0, 2)
        handle.seek(0)
        return bool(walk and walk(handle, size))
    except (OSError, ValueError, struct.error):
        return False


class _BytesReader:
    """Bytes read like a file, for the walks."""
    def __init__(self, data: bytes) -> None:
        self.data, self.at = bytes(data), 0

    def read(self, count: int = -1) -> bytes:
        part = self.data[self.at:] if count < 0 else self.data[self.at:self.at + count]
        self.at += len(part)
        return part

    def seek(self, offset: int, whence: int = 0) -> int:
        self.at = max(0, offset + (self.at if whence == 1 else len(self.data) if whence == 2 else 0))
        return self.at

    def tell(self) -> int:
        return self.at


def _png_whole(handle: Any, size: int) -> bool:
    """Signature, IHDR with its CRC, an IDAT with data, IEND with its CRC."""
    if handle.read(8) != b'\x89PNG\r\n\x1a\n':
        return False
    head = handle.read(25)
    if len(head) < 25 or head[:8] != b'\x00\x00\x00\x0dIHDR' or zlib.crc32(head[4:21]) != int.from_bytes(head[21:25], 'big') or bytes(4) in (head[8:12], head[12:16]):
        return False
    pixels = False
    while len(chunk := handle.read(8)) == 8:
        length, kind = int.from_bytes(chunk[:4], 'big'), chunk[4:]
        if kind == b'IEND':
            return pixels and chunk[:4] == bytes(4) and handle.read(4) == b'\xaeB`\x82'
        pixels = pixels or (kind == b'IDAT' and length > 0)
        if handle.seek(length + 4, 1) > size:
            return False
    return False


def _jpeg_whole(handle: Any, size: int) -> bool:
    """Start, marker segments (fill bytes allowed) with a frame before the
    first scan, scan data and an end marker after it."""
    if handle.read(2) != b'\xff\xd8':
        return False
    frame = False
    for _ in range(10_000):
        marker = handle.read(1)
        if marker != b'\xff':
            return False
        while marker == b'\xff':
            marker = handle.read(1)
        if not marker or marker == b'\xd9':
            return False
        if marker in {b'\x01', *(bytes([n]) for n in range(0xD0, 0xD8))}:
            continue
        length = int.from_bytes(handle.read(2), 'big')
        if length < 2 or handle.seek(length - 2, 1) >= size:
            return False
        if marker == b'\xda':
            return frame and _found_after(handle, b'\xff\xd9')
        frame = frame or marker[0] in (0xC0, 0xC1, 0xC2, 0xC3, 0xC5, 0xC6, 0xC7, 0xC9, 0xCA, 0xCB, 0xCD, 0xCE, 0xCF)
    return False


def _found_after(handle: Any, mark: bytes) -> bool:
    """Whether mark comes later in the file (in scan data, 0xFF is never followed by 0xD9 but at the end)."""
    tail = b''
    while block := handle.read(1 << 20):
        if mark in tail + block:
            return True
        tail = block[-1:]
    return False


def _gif_whole(handle: Any, size: int) -> bool:
    """Header, colour tables, extensions and images with their data blocks, trailer."""
    head = handle.read(13)
    if len(head) < 13 or head[:6] not in (b'GIF87a', b'GIF89a') or head[6:8] == bytes(2) or head[8:10] == bytes(2):
        return False
    if head[10] & 0x80:
        handle.seek(3 << ((head[10] & 7) + 1), 1)
    images = 0
    while block := handle.read(1):
        if block == b';':
            return images > 0
        if block == b',':
            image = handle.read(9)
            if len(image) < 9:
                return False
            if image[8] & 0x80:
                handle.seek(3 << ((image[8] & 7) + 1), 1)
            handle.read(1)
            images += 1
        elif block == b'!':
            handle.read(1)
        else:
            return False
        data = 0
        while (count := handle.read(1)) != b'\x00':
            if not count:
                return False
            handle.seek(count[0], 1)
            data += count[0]
        if block == b',' and not data:
            return False
    return False


def _webp_picture(handle: Any, size: int) -> bool:
    head = handle.read(12)
    return len(head) == 12 and head[:4] == b'RIFF' and head[8:12] == b'WEBP' and _webp_whole(handle, 8 + int.from_bytes(head[4:8], 'little'))


def _avif_whole(handle: Any, size: int) -> bool:
    """Top-level boxes each inside the file: ftyp naming avif or avis first,
    a meta box, and an mdat with data."""
    meta = mdat = False
    at = 0
    for number in range(10_000):
        if size - at < 8:
            return meta and mdat and at <= size
        box = handle.read(8)
        length, kind, header = int.from_bytes(box[:4], 'big'), box[4:], 8
        if length == 1:
            length, header = int.from_bytes(handle.read(8), 'big'), 16
        length = length or size - at
        if length < header or at + length > size:
            return False
        if number == 0:
            brands = handle.read(length - header) if kind == b'ftyp' and length <= 4096 else b''
            if not {b'avif', b'avis'} & {brands[i:i + 4] for i in range(0, len(brands) - 3, 4)}:
                return False
        meta, mdat = meta or kind == b'meta', mdat or (kind == b'mdat' and length > header)
        at += length
        handle.seek(at)
    return False


def project_image_sizes(project: Path) -> Callable[[str], tuple[int, int] | None]:
    """The sizes of the project's media files by the address an image names,
    read as the build reads it; each file once per build."""
    from .config import read_site_config
    from .html_reading import attribute_unescape
    from .media import _normal_media_usage_url
    base_url = str(read_site_config(project).get('base_url') or '')
    static = (project / 'static').resolve()
    seen: dict[str, tuple[int, int] | None] = {}

    def lookup(src: str) -> tuple[int, int] | None:
        url = _normal_media_usage_url(attribute_unescape(src), base_url, decoded=True)
        if not url:
            return None
        if url not in seen:
            path = project / 'static' / url.lstrip('/')
            found = None
            try:
                # The build never follows a link, a folder on the way included; neither does this (PN-12).
                folder = project / 'static'
                linked = folder.is_symlink()
                for part in Path(url.lstrip('/')).parts[:-1]:
                    folder = folder / part
                    linked = linked or folder.is_symlink()
                if not linked and not path.is_symlink() and path.is_file():
                    path.resolve().relative_to(static)
                    found = pixel_size(path)
            except (OSError, ValueError):
                found = None
            seen[url] = found
        return seen[url]
    return lookup


def size_attributes(src: str) -> str:
    """ width="…" height="…" of the picture itself and the same size as the
    one it has before loading, or ''. The shared stylesheet sets width and
    height back to "auto" with no weight of its own (:where), so every rule of
    a theme or the own CSS stands as before and the picture is drawn exactly
    as large as without the numbers. Its own size while loading comes from
    contain-intrinsic-size: Chrome kept no place for a picture whose width the
    stylesheet leaves to it, Firefox did with the numbers alone. A web space
    that forbids inline styles leaves it as it was without them."""
    lookup = IMAGE_SIZES.get()
    found = lookup(src) if lookup is not None else None
    if not found:
        return ''
    width, height = found
    return f' width="{width}" height="{height}" style="contain:size;contain-intrinsic-size:{width}px {height}px"'


def limited_size(width: int, height: int, size: str) -> tuple[int, int]:
    """The size a picture is shown in for its size class, for a reader that
    knows no classes (FD-2): a wider one gets the width of its class and the
    height that keeps its proportions; a smaller one is never enlarged."""
    limit = SIZE_LIMITS.get(size)
    if limit and width > limit:
        return (limit, max(1, round(height * limit / width)))
    return (width, height)
