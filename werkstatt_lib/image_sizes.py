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
"""
from __future__ import annotations

import struct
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
    picture (a still one or a frame) among them."""
    if handle.seek(0, 2) < riff_end:
        return False
    position, kinds = 12, set()
    while position + 8 <= riff_end:
        handle.seek(position)
        kind, length = struct.unpack('<4sI', handle.read(8))
        position += 8 + length + (length & 1)
        if position - (length & 1) > riff_end:
            return False
        kinds.add(kind)
    return bool(kinds & {b'VP8 ', b'VP8L', b'ANMF'})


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
