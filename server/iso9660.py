"""Pure-stdlib ISO 9660 (ECMA-119) read-only image reader for FNDRIVE Phase 2.

Parses Primary Volume Descriptors and directory trees from standard
2048-byte-sector ISO 9660 images so FNDRIVE can serve CD-ROM files over
the existing Phase 1 D* verbs and raw 2048-byte sectors over DSECTOR.
"""

from collections import OrderedDict
import os
import struct
import threading
from pathlib import Path

ISO_SECTOR_SIZE = 2048
PVD_START_LBA = 16
PVD_SCAN_LIMIT = 32
MAX_ISO_DIR_BYTES = 1024 * 1024  # 1 MiB (512 sectors) cap per directory extent
MAX_DIR_CACHE = 128

ATTR_READONLY = 0x01
ATTR_HIDDEN = 0x02
ATTR_DIRECTORY = 0x10


class IsoFormatError(OSError):
    """Malformed or out-of-bounds ISO 9660 on-disc metadata."""


def iso_datetime_to_fat(raw):
    """Convert a 7-byte ISO 9660 directory recording date/time to (fat_time, fat_date)."""
    if len(raw) < 6:
        return 0, (1 << 5) | 1
    year = 1900 + raw[0]
    month = raw[1]
    day = raw[2]
    hour = raw[3]
    minute = raw[4]
    second = raw[5]
    if year < 1980 or not (1 <= month <= 12) or not (1 <= day <= 31):
        return 0, (1 << 5) | 1
    year = min(year, 2107)
    fat_time = (
        ((min(hour, 23) & 0x1F) << 11)
        | ((min(minute, 59) & 0x3F) << 5)
        | ((min(second, 59) // 2) & 0x1F)
    )
    fat_date = (((year - 1980) & 0x7F) << 9) | ((month & 0x0F) << 5) | (day & 0x1F)
    return fat_time, fat_date


def _clean_iso_name(raw_id, is_dir):
    """Normalize an ISO 9660 file identifier to a DOS-style name.

    Strips the ';version' suffix (e.g. 'README.TXT;1' -> 'README.TXT')
    and any trailing dot left on extensionless files ('DOOM.;1' -> 'DOOM').
    Returns None if the identifier contains path separators or control bytes.
    """
    if any(b < 0x20 or b == 0x7F or b in (ord("/"), ord("\\")) for b in raw_id):
        return None
    try:
        name = raw_id.decode("ascii")
    except UnicodeDecodeError:
        name = raw_id.decode("latin-1")
    if not is_dir:
        semi = name.find(";")
        if semi != -1:
            name = name[:semi]
        if name.endswith("."):
            name = name[:-1]
    if not name or "/" in name or "\\" in name:
        return None
    return name


class IsoEntry:
    """One file or directory record parsed from an ISO 9660 image."""

    __slots__ = ("name", "lba", "size", "is_dir", "is_hidden", "fat_time", "fat_date")

    def __init__(self, name, lba, size, is_dir, is_hidden, fat_time, fat_date):
        self.name = name
        self.lba = lba
        self.size = size
        self.is_dir = is_dir
        self.is_hidden = is_hidden
        self.fat_time = fat_time
        self.fat_date = fat_date

    def dos_attr(self):
        attr = ATTR_READONLY
        if self.is_dir:
            attr |= ATTR_DIRECTORY
        if self.is_hidden:
            attr |= ATTR_HIDDEN
        return attr

    def metadata(self):
        size = 0 if self.is_dir else min(self.size, 0xFFFFFFFF)
        return struct.pack("<BHHI", self.dos_attr(), self.fat_time, self.fat_date, size)


def _parse_dir_record(buf, offset):
    """Parse one ISO 9660 directory record at `offset`.

    Returns `(rec_len, entry_or_none)` where `entry_or_none` is `None` for
    the special '.' (0x00) and '..' (0x01) records or screened unsafe names.
    Raises `IsoFormatError` on truncated or structurally invalid records.
    """
    rec_len = buf[offset]
    if rec_len == 0:
        return 0, None
    if rec_len < 34 or offset + rec_len > len(buf):
        raise IsoFormatError("truncated ISO 9660 directory record")
    lba = struct.unpack_from("<I", buf, offset + 2)[0]
    size = struct.unpack_from("<I", buf, offset + 10)[0]
    fat_time, fat_date = iso_datetime_to_fat(buf[offset + 18 : offset + 25])
    flags = buf[offset + 25]
    id_len = buf[offset + 32]
    if 33 + id_len > rec_len:
        raise IsoFormatError("ISO 9660 directory record identifier exceeds record length")
    raw_id = buf[offset + 33 : offset + 33 + id_len]
    if raw_id in (b"\x00", b"\x01"):
        return rec_len, None
    is_dir = bool(flags & 0x02)
    is_hidden = bool(flags & 0x01)
    name = _clean_iso_name(raw_id, is_dir)
    if name is None:
        return rec_len, None
    return rec_len, IsoEntry(name, lba, size, is_dir, is_hidden, fat_time, fat_date)


class IsoImage:
    """Thread-safe read-only ISO 9660 image reader."""

    def __init__(self, path):
        self.path = Path(path).resolve()
        self._lock = threading.Lock()
        self.file_size = os.path.getsize(self.path)
        if self.file_size < (PVD_START_LBA + 1) * ISO_SECTOR_SIZE:
            raise IsoFormatError(f"ISO image too small: {self.path}")

        self.volume_id = ""
        self.total_sectors = 0
        self.image_bytes = 0
        self.root = None
        self._dir_cache = OrderedDict()
        self._parse_pvd()

    def _read_bytes(self, offset, count):
        with self._lock:
            with open(self.path, "rb") as fh:
                fh.seek(offset)
                return fh.read(count)

    def _validate_extent(self, lba, size, *, max_bytes=None):
        if lba < 0 or size < 0:
            raise IsoFormatError("negative ISO extent")
        if max_bytes is not None and size > max_bytes:
            raise IsoFormatError(f"ISO directory extent exceeds {max_bytes} B cap")
        byte_off = lba * ISO_SECTOR_SIZE
        if byte_off + size > self.image_bytes:
            raise IsoFormatError("ISO extent exceeds image bounds")
        return byte_off

    def _parse_pvd(self):
        pvd = None
        for lba in range(PVD_START_LBA, PVD_SCAN_LIMIT):
            sec = self._read_bytes(lba * ISO_SECTOR_SIZE, ISO_SECTOR_SIZE)
            if len(sec) < ISO_SECTOR_SIZE:
                break
            if sec[1:6] != b"CD001" or sec[6] != 1:
                raise IsoFormatError("invalid ISO 9660 volume descriptor signature")
            vtype = sec[0]
            if vtype == 1:
                pvd = sec
                break
            if vtype == 255:
                break
        if pvd is None:
            raise IsoFormatError("ISO 9660 Primary Volume Descriptor not found")

        block_size = struct.unpack_from("<H", pvd, 128)[0]
        if block_size != ISO_SECTOR_SIZE:
            raise IsoFormatError(f"unsupported ISO logical block size: {block_size}")

        vol_sectors = struct.unpack_from("<I", pvd, 80)[0]
        max_file_sectors = self.file_size // ISO_SECTOR_SIZE
        self.total_sectors = min(vol_sectors, max_file_sectors)
        if self.total_sectors <= PVD_START_LBA:
            raise IsoFormatError("invalid ISO volume space size")
        self.image_bytes = self.total_sectors * ISO_SECTOR_SIZE

        # Preserve full stripped 32-byte PVD volume identifier (no silent truncation).
        raw_label = pvd[40:72].decode("ascii", errors="ignore").strip()
        self.volume_id = "".join(
            ch for ch in raw_label if 0x20 <= ord(ch) < 0x7F and ch not in "/\\"
        ).strip()

        # Root directory record lives at PVD offset 156..190 (34 bytes).
        root_rec = pvd[156:190]
        if root_rec[0] < 34:
            raise IsoFormatError("invalid ISO root directory record length")
        root_lba = struct.unpack_from("<I", root_rec, 2)[0]
        root_size = struct.unpack_from("<I", root_rec, 10)[0]
        if root_size == 0:
            raise IsoFormatError("empty ISO root directory extent")
        self._validate_extent(root_lba, root_size, max_bytes=MAX_ISO_DIR_BYTES)
        fat_time, fat_date = iso_datetime_to_fat(root_rec[18:25])
        self.root = IsoEntry("", root_lba, root_size, True, False, fat_time, fat_date)

    def read_sector(self, lba, offset=0, count=ISO_SECTOR_SIZE):
        if lba < 0 or lba >= self.total_sectors:
            raise IndexError(f"LBA {lba} out of range 0..{self.total_sectors - 1}")
        if offset < 0 or count < 0 or offset + count > ISO_SECTOR_SIZE:
            raise ValueError("sector slice out of 2048-byte bounds")
        data = self._read_bytes(lba * ISO_SECTOR_SIZE + offset, count)
        if len(data) != count:
            raise OSError("short ISO sector read")
        return data

    def read_file(self, entry, offset, count):
        if entry.is_dir:
            raise IsADirectoryError(entry.name)
        if offset >= entry.size or count <= 0:
            return b""
        want = min(count, entry.size - offset)
        byte_off = entry.lba * ISO_SECTOR_SIZE + offset
        if byte_off + want > self.image_bytes:
            raise IsoFormatError("ISO file extent exceeds image bounds")
        data = self._read_bytes(byte_off, want)
        if len(data) != want:
            raise OSError("short ISO file read")
        return data

    def list_dir(self, dir_entry):
        if not dir_entry.is_dir:
            raise NotADirectoryError(dir_entry.name)
        byte_off = self._validate_extent(
            dir_entry.lba, dir_entry.size, max_bytes=MAX_ISO_DIR_BYTES
        )
        key = (dir_entry.lba, dir_entry.size)
        with self._lock:
            cached = self._dir_cache.get(key)
            if cached is not None:
                self._dir_cache.move_to_end(key)
                return cached

        raw = self._read_bytes(byte_off, dir_entry.size)
        if len(raw) != dir_entry.size:
            raise IsoFormatError("short ISO directory extent read")
        entries = []
        pos = 0
        total = len(raw)
        while pos < total:
            rec_len = raw[pos]
            if rec_len == 0:
                # Zero padding to the next 2048-byte sector boundary.
                next_sec = ((pos // ISO_SECTOR_SIZE) + 1) * ISO_SECTOR_SIZE
                pos = next_sec
                continue
            step, entry = _parse_dir_record(raw, pos)
            if entry is not None:
                entries.append(entry)
            pos += step
        with self._lock:
            self._dir_cache[key] = entries
            self._dir_cache.move_to_end(key)
            while len(self._dir_cache) > MAX_DIR_CACHE:
                self._dir_cache.popitem(last=False)
        return entries

    def toc_info(self):
        """Return (total_sectors, first_track, last_track, leadout_lba, tracks).

        Each track tuple is (track_no, adr_ctrl, start_lba). Data-only ISO
        9660 images expose a single Mode 1 data track (ADR=1, CTRL=4 -> 0x14)
        starting at LBA 0.
        """
        tracks = [(1, 0x14, 0)]
        return self.total_sectors, 1, 1, self.total_sectors, tracks
