"""Minimal streaming GeoTIFF reader (standard library only; no GDAL/numpy in this environment).

Reads single-band rasters block by block (tiles or strips) so a national 100 m grid never has to fit in memory.
Supports classic TIFF and BigTIFF; compression none (1), LZW (5) and Deflate (8, 32946); predictor 1, 2 and 3
(GDAL floating-point predictor); sample formats uint/int/float of 8-64 bits. Georeferencing is read from
ModelPixelScale + ModelTiepoint and the GeoKey directory (EPSG code), and GDAL_NODATA.

Anything outside that subset raises GeoTiffError instead of returning wrong numbers.
"""

from __future__ import annotations

import struct
import zlib
from array import array
from dataclasses import dataclass
from itertools import accumulate
from pathlib import Path
from typing import Iterator


class GeoTiffError(ValueError):
    pass


_TYPES = {1: ("B", 1), 2: ("s", 1), 3: ("H", 2), 4: ("I", 4), 5: ("I", 8), 6: ("b", 1), 7: ("B", 1),
          8: ("h", 2), 9: ("i", 4), 10: ("i", 8), 11: ("f", 4), 12: ("d", 8), 16: ("Q", 8), 17: ("q", 8), 18: ("Q", 8)}


@dataclass
class Block:
    row0: int  # first raster row of the block
    col0: int  # first raster column of the block
    rows: int  # rows that hold data (edge tiles are cropped)
    cols: int
    values: array  # row-major, `cols` values per row


def lzw_decode(data: bytes) -> bytes:
    """TIFF LZW (MSB-first codes, early change)."""
    out = bytearray()
    table = [bytes([i]) for i in range(256)] + [b"", b""]
    bits, prev = 9, None
    buf = nbits = 0
    for byte in data:
        buf = (buf << 8) | byte
        nbits += 8
        while nbits >= bits:
            nbits -= bits
            code = (buf >> nbits) & ((1 << bits) - 1)
            if code == 257:  # end of information
                return bytes(out)
            if code == 256:  # clear
                table = table[:258]
                bits, prev = 9, None
                continue
            if prev is None:
                entry = table[code]
            elif code < len(table):
                entry = table[code]
                table.append(prev + entry[:1])
            elif code == len(table):
                entry = prev + prev[:1]
                table.append(entry)
            else:
                raise GeoTiffError("corrupt LZW stream")
            out += entry
            prev = entry
            if len(table) + 1 >= (1 << bits) and bits < 12:
                bits += 1
    return bytes(out)


class GeoTiff:
    def __init__(self, path: Path):
        self.path = Path(path)
        self.f = open(self.path, "rb")
        head = self.f.read(16)
        if head[:2] not in (b"II", b"MM"):
            raise GeoTiffError("not a TIFF file")
        self.bo = "<" if head[:2] == b"II" else ">"
        magic = struct.unpack(self.bo + "H", head[2:4])[0]
        self.big = magic == 43
        if magic not in (42, 43):
            raise GeoTiffError(f"unknown TIFF magic {magic}")
        ifd = struct.unpack(self.bo + "Q", head[8:16])[0] if self.big else struct.unpack(self.bo + "I", head[4:8])[0]
        self.tags = self._read_ifd(ifd)
        g = self.tag
        self.width, self.height = g(256)[0], g(257)[0]
        self.bits = g(258)[0]
        self.compression = g(259, (1,))[0]
        self.predictor = g(317, (1,))[0]
        self.spp = g(277, (1,))[0]
        self.sample_format = g(339, (1,))[0]
        if self.spp != 1:
            raise GeoTiffError(f"{self.spp} samples per pixel; only single-band rasters are supported")
        if self.compression not in (1, 5, 8, 32946):
            raise GeoTiffError(f"unsupported compression {self.compression}")
        if self.predictor not in (1, 2, 3):
            raise GeoTiffError(f"unsupported predictor {self.predictor}")
        self.typecode = {(3, 32): "f", (3, 64): "d", (1, 8): "B", (1, 16): "H", (1, 32): "I", (2, 8): "b",
                         (2, 16): "h", (2, 32): "i"}.get((self.sample_format, self.bits))
        if not self.typecode:
            raise GeoTiffError(f"unsupported sample format {self.sample_format}/{self.bits}-bit")
        self.tiled = 322 in self.tags
        if self.tiled:
            self.bw, self.bh = g(322)[0], g(323)[0]
            self.offsets, self.counts = g(324), g(325)
        else:
            self.bw, self.bh = self.width, g(278, (self.height,))[0]
            self.offsets, self.counts = g(273), g(279)
        scale, tie = g(33550, None), g(33922, None)
        if not scale or not tie:
            raise GeoTiffError("no ModelPixelScale/ModelTiepoint: not georeferenced as expected")
        if tie[0] != 0 or tie[1] != 0:
            raise GeoTiffError("tiepoint not at pixel (0, 0)")
        self.dx, self.dy = scale[0], scale[1]
        self.x0, self.y0 = tie[3], tie[4]  # upper-left corner of pixel (0, 0)
        self.epsg = self._epsg()
        self.raster_is_point = self._geokey(1025) == 2  # PixelIsPoint shifts the grid by half a pixel
        nd = g(42113, None)
        self.nodata = float(nd.decode("ascii").strip("\x00 ")) if isinstance(nd, bytes) and nd.strip(b"\x00 ") else None
        meta = g(42112, None)
        self.gdal_metadata = meta.decode("utf-8", "replace").strip("\x00") if isinstance(meta, bytes) else ""

    # ------------------------------------------------------------------ tags
    def _read_ifd(self, off: int) -> dict:
        f, bo = self.f, self.bo
        f.seek(off)
        n = struct.unpack(bo + ("Q" if self.big else "H"), f.read(8 if self.big else 2))[0]
        esz = 20 if self.big else 12
        raw = f.read(n * esz)
        tags = {}
        for i in range(n):
            e = raw[i * esz:(i + 1) * esz]
            tag, typ = struct.unpack(bo + "HH", e[:4])
            cnt = struct.unpack(bo + ("Q" if self.big else "I"), e[4:12 if self.big else 8])[0]
            tags[tag] = (typ, cnt, e[12:20] if self.big else e[8:12])
        return tags

    def tag(self, code: int, default=KeyError):
        if code not in self.tags:
            if default is KeyError:
                raise GeoTiffError(f"missing TIFF tag {code}")
            return default
        typ, cnt, raw = self.tags[code]
        fmt, size = _TYPES.get(typ, ("B", 1))
        total = size * cnt
        if total <= len(raw):
            data = raw[:total]
        else:
            off = struct.unpack(self.bo + ("Q" if self.big else "I"), raw)[0]
            self.f.seek(off)
            data = self.f.read(total)
        if typ in (2, 7):
            return data
        if typ in (5, 10):
            v = struct.unpack(self.bo + fmt * (2 * cnt), data)
            return tuple(v[i] / v[i + 1] for i in range(0, len(v), 2))
        return struct.unpack(self.bo + fmt * cnt, data)

    def _geokey(self, key: int):
        keys = self.tag(34735, None)
        if not keys:
            return None
        for i in range(4, len(keys), 4):
            if keys[i] == key and keys[i + 1] == 0:
                return keys[i + 3]
        return None

    def _epsg(self) -> int | None:
        return self._geokey(2048) or self._geokey(3072)  # geographic or projected CRS code

    # ------------------------------------------------------------------ geometry
    def pixel_centre(self, row: int, col: int) -> tuple[float, float]:
        """(lat, lon) of a pixel centre."""
        half = 0.0 if self.raster_is_point else 0.5
        return self.y0 - (row + half) * self.dy, self.x0 + (col + half) * self.dx

    def window(self, south: float, west: float, north: float, east: float) -> tuple[int, int, int, int]:
        """Pixel window (row0, col0, row1, col1), end-exclusive, covering a lat/lon box."""
        r0 = max(0, int((self.y0 - north) / self.dy))
        r1 = min(self.height, int((self.y0 - south) / self.dy) + 1)
        c0 = max(0, int((west - self.x0) / self.dx))
        c1 = min(self.width, int((east - self.x0) / self.dx) + 1)
        return r0, c0, r1, c1

    # ------------------------------------------------------------------ pixels
    def _pillow_decode(self, data: bytes, rows: int, cols: int) -> array | None:
        """Fast path: wrap one compressed block as the only strip of a minimal TIFF and let libtiff (via Pillow)
        decode it, predictor included. Returns None when Pillow is unavailable or declines the block."""
        try:
            from PIL import Image
        except ImportError:
            return None
        mode = {"f": "F", "B": "L", "i": "I"}.get(self.typecode)
        if mode is None:
            return None
        entries = [(256, 4, cols), (257, 4, rows), (258, 3, self.bits), (259, 3, self.compression), (262, 3, 1),
                   (273, 4, 0), (277, 3, 1), (278, 4, rows), (279, 4, len(data)), (284, 3, 1), (317, 3, self.predictor),
                   (339, 3, self.sample_format)]
        ifd_len = 2 + 12 * len(entries) + 4
        strip_at = 8 + ifd_len
        body = bytearray(b"II*\x00" + struct.pack("<I", 8) + struct.pack("<H", len(entries)))
        for tag, typ, val in entries:
            val = strip_at if tag == 273 else val
            body += struct.pack("<HHI", tag, typ, 1) + (struct.pack("<HH", val, 0) if typ == 3 else struct.pack("<I", val))
        body += struct.pack("<I", 0) + data
        try:
            from io import BytesIO
            im = Image.open(BytesIO(bytes(body)))
            im.load()
            out = array(self.typecode)
            out.frombytes(im.tobytes())
        except Exception:  # noqa: BLE001 - any decoder refusal falls back to the pure-Python path
            return None
        return out if len(out) == rows * cols else None

    def _decode(self, i: int, rows: int, cols_stored: int) -> array:
        self.f.seek(self.offsets[i])
        data = self.f.read(self.counts[i])
        if self.compression in (5, 8, 32946) and self.bo == "<" and self.typecode in ("f", "B", "i"):
            fast = self._pillow_decode(data, rows, cols_stored)
            if fast is not None:
                return fast
        if self.compression == 5:
            data = lzw_decode(data)
        elif self.compression in (8, 32946):
            data = zlib.decompress(data)
        size = self.bits // 8
        need = rows * cols_stored * size
        if len(data) < need:
            raise GeoTiffError(f"block {i}: {len(data)} bytes, expected {need}")
        data = data[:need]
        host_le = array("H", [1]).tobytes() == b"\x01\x00"
        if self.predictor == 3:
            # TIFF floating-point predictor (libtiff fpAcc): per row, undo the bytewise delta, then interleave the
            # byte planes (plane 0 = most significant byte) into host byte order. No byte swap afterwards.
            rowlen = cols_stored * size
            out = bytearray(need)
            for r in range(rows):
                seg = bytes(accumulate(data[r * rowlen:(r + 1) * rowlen], lambda a, b: (a + b) & 255))
                for k in range(size):
                    pos = size - 1 - k if host_le else k
                    out[r * rowlen + pos:(r + 1) * rowlen:size] = seg[k * cols_stored:(k + 1) * cols_stored]
            data = bytes(out)
        vals = array(self.typecode)
        vals.frombytes(data)
        if self.predictor != 3 and (self.bo == "<") != host_le:
            vals.byteswap()
        if self.predictor == 2:
            for r in range(rows):
                base = r * cols_stored
                for c in range(1, cols_stored):
                    vals[base + c] += vals[base + c - 1]
        return vals

    def blocks(self, row0: int = 0, col0: int = 0, row1: int | None = None, col1: int | None = None) -> Iterator[Block]:
        """Yield the blocks intersecting a pixel window (cropped to the raster, not to the window)."""
        row1 = self.height if row1 is None else row1
        col1 = self.width if col1 is None else col1
        across = -(-self.width // self.bw)
        for br in range(row0 // self.bh, -(-row1 // self.bh)):
            for bc in range(col0 // self.bw, -(-col1 // self.bw)) if self.tiled else [0]:
                i = br * across + bc if self.tiled else br
                r0, c0 = br * self.bh, bc * self.bw
                rows = min(self.bh, self.height - r0)
                cols = min(self.bw, self.width - c0)
                stored_rows = self.bh if self.tiled else rows
                vals = self._decode(i, stored_rows if self.tiled else rows, self.bw)
                if cols != self.bw or (self.tiled and rows != self.bh):
                    vals = array(self.typecode, (v for r in range(rows) for v in vals[r * self.bw:r * self.bw + cols]))
                yield Block(r0, c0, rows, cols, vals)

    def close(self) -> None:
        self.f.close()
