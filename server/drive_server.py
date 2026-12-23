"""FNDRIVE Phase 1 host drive-session server.

Implements the owner-signed wire contract (WIRE-CONTRACT-DRAFT.md,
candidate 2): a dedicated drive mode on TCP where the DOS redirector
initiates, authenticates with an RC8-style role profile, switches to
16-byte binary framing after DRIVE 1, and issues D* file verbs against
named workspaces (aliases) whose policy is enforced here, server-side,
as FerricNet policy has always been.

Design notes that are not obvious from the contract text:

- The server matches the presented AUTH key against every configured
  role profile. The DOS side selects its profile; the server cannot
  know which role is calling until the key identifies it, and the
  contract allows exactly one AUTH attempt, so trying each configured
  profile locally is the only shape that works.
- Effective write permission is recomputed on every mutation, never
  cached at ATTACH time, because the contract requires enforcement to
  repeat per operation (a profile or workspace change between attach
  and write must take effect).
- Directory entries whose names are not valid 8.3, or whose case-folded
  form collides with a sibling, are hidden: they are never returned by
  DFIND, cannot be addressed by DSTAT/DOPEN, and are counted so ATTACH
  can report how many entries the DOS side cannot see (SPEC D2).
- Keys are compared in memory only. Nothing in this file logs, prints,
  or persists key material; the audit log records events, not secrets.

Standard library only, so the same file runs on the owner's Windows
host and on Linux.
"""

import errno
import json
import os
import re
import secrets
import shutil
import socket
import struct
import sys
import importlib.util
import threading
import time
from pathlib import Path


def _load_iso9660():
    try:
        from . import iso9660 as mod
        return mod
    except ImportError:
        pass
    try:
        import iso9660 as mod
        return mod
    except ImportError:
        pass
    iso_path = Path(__file__).resolve().parent / "iso9660.py"
    spec = importlib.util.spec_from_file_location("_fndrive_iso9660", iso_path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


_iso9660 = _load_iso9660()
ISO_SECTOR_SIZE = _iso9660.ISO_SECTOR_SIZE
IsoFormatError = _iso9660.IsoFormatError
IsoImage = _iso9660.IsoImage

# --- Contract constants (WIRE-CONTRACT-DRAFT.md sections 1-5) ---

BANNER = b"220 FERRICNET DRIVE 1\r\n"
LINE_LIMIT = 160  # bytes including CRLF, section 1 step 1
HEADER = struct.Struct("<2sBBBBHIHH")  # exactly 16 bytes, section 3
MAX_BODY = 512
MAX_CHUNK = 502  # DREAD/DWRITE/DSECTOR count bounds, section 4
MAX_BULK = 32768  # bulk-amendment DREAD/DWRITE count bound, section 3
FLAG_MORE = 0x01  # header byte 14 bit 0: another bulk frame follows
MAX_PATH = 126  # P field bound, section 4
FRAME_MAGIC = b"FD"
FRAME_VERSION = 1
KIND_REQUEST = 0
KIND_SUCCESS = 1
KIND_ERROR = 2

OP_ATTACH = 0x01
OP_DETACH = 0x02
OP_HEALTH = 0x03
OP_CAPS = 0x04
OP_DOPEN = 0x10
OP_DCREATE = 0x11
OP_DREAD = 0x12
OP_DWRITE = 0x13
OP_DSEEK = 0x14
OP_DCLOSE = 0x15
OP_DSTAT = 0x16
OP_DFIND = 0x17
OP_DMKDIR = 0x18
OP_DRMDIR = 0x19
OP_DREN = 0x1A
OP_DDEL = 0x1B
OP_DATTR = 0x1C
OP_DFREE = 0x1D
OP_DSECTOR = 0x1E
OP_DCDINFO = 0x1F

# DOS error codes, contract section 5 table (hex values as integers).
ERR_NOT_FOUND = 0x02
ERR_PATH_NOT_FOUND = 0x03
ERR_TOO_MANY = 0x04
ERR_DENIED = 0x05
ERR_STALE_HANDLE = 0x06
ERR_NO_MORE = 0x12
ERR_WRITE_PROTECTED = 0x13
ERR_SEEK = 0x19
ERR_WRITE_FAULT = 0x1D
ERR_READ_FAULT = 0x1E
ERR_GENERAL = 0x1F
ERR_EXISTS = 0x50
ERR_INVALID = 0x57
ERR_DISK_FULL = 0x70

ATTR_READONLY = 0x01
ATTR_HIDDEN = 0x02
ATTR_SYSTEM = 0x04
ATTR_DIRECTORY = 0x10
ATTR_ARCHIVE = 0x20

# DRIVE 1 acceptance set. The contract says the host must support the
# presented code page and DOS version or refuse, but never enumerates
# the supported values; 437/850 and DOS major 7 are the bench reality
# (flagged in Handoff.md for review, not silently widened later).
ACCEPT_CODEPAGES = {437, 850}
ACCEPT_DOS_MAJOR = {7}

DEVICE_NAMES = {"CON", "PRN", "AUX", "NUL"} | {
    f"{prefix}{n}" for prefix in ("COM", "LPT") for n in range(1, 10)
}

# Valid 8.3 component characters beyond A-Z and 0-9 (DOS set).
_NAME_CHARS = set("ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789$%'-_@~`!(){}^#&")
_ALIAS_RE = re.compile(r"[A-Z0-9]{1,8}\Z")
_KEY_RE = re.compile(r"[0-9a-fA-F]{32}\Z")


class DriveError(Exception):
    """A failure that maps to a DOS error status in the reply frame."""

    def __init__(self, status):
        super().__init__(f"DOS error {status:02X}h")
        self.status = status


def storage_error(exc, fallback):
    # Win32 reports both ERROR_HANDLE_DISK_FULL and ERROR_DISK_FULL.
    if exc.errno == errno.ENOSPC or getattr(exc, "winerror", None) in (39, 112):
        return DriveError(ERR_DISK_FULL)
    return DriveError(fallback)


class FramingError(Exception):
    """A framing violation; the contract closes the connection on these."""


# --- Name and path policy ---

class OemNames:
    """A session selects a single-byte alphabet. Never expand a DOS byte."""
    def __init__(self, number):
        self.codec = f"cp{number}"
        alphabet = bytes(range(256)).decode(self.codec)
        self.extended = frozenset(alphabet[128:])
        self.table = {ord(ch): ch.upper() for ch in alphabet
                      if len(ch.upper()) == 1 and ch.upper() in alphabet}

    def fold(self, text):
        return text.translate(self.table)

    def valid(self, name):
        # Reject unrepresentable characters before folding. Otherwise a
        # Unicode-only host spelling could masquerade as an OEM name.
        if not name or len(name) > 12 or is_device_component(name):
            return False
        base, dot, ext = name.partition(".")
        if not base or len(base) > 8 or len(ext) > 3 or (dot and not ext):
            return False
        return all(ch in self.extended or (ch.isascii() and ch.upper() in _NAME_CHARS)
                   for ch in base + ext)


OEM = {number: OemNames(number) for number in ACCEPT_CODEPAGES}


def is_device_component(name):
    """DOS device names are reserved with or without an extension."""
    stem = name.upper().partition(".")[0]
    # Windows recognizes these superscript digits in DOS device names.
    return stem.translate(str.maketrans("\u00b9\u00b2\u00b3", "123")) in DEVICE_NAMES


def dos_attr(path):
    """Recompute the DOS attribute byte from host state.

    A host filesystem cannot store the DOS archive/hidden/system bits;
    archive is reported for regular files (FAT sets it on write, and
    backup tools on the DOS side expect it), directory and read-only
    come from the host entry itself. Flagged in Handoff.md.
    """
    attr = 0
    if path.is_dir():
        attr |= ATTR_DIRECTORY
    elif path.is_file():
        attr |= ATTR_ARCHIVE
    # Mode bits, not os.access: an access check answers for the current
    # user (and root bypasses it), while the DOS read-only bit is a
    # property of the entry itself.
    if path.stat().st_mode & 0o222 == 0:
        attr |= ATTR_READONLY
    return attr


def fat_datetime(mtime):
    """FAT time/date words at two-second resolution, server-local time."""
    t = time.localtime(mtime)
    fat_time = (t.tm_hour << 11) | (t.tm_min << 5) | (t.tm_sec // 2)
    year = min(2107, max(1980, t.tm_year))
    fat_date = ((year - 1980) << 9) | (t.tm_mon << 5) | t.tm_mday
    return fat_time, fat_date


def metadata(path):
    """The contract's M block: attr, FAT time, FAT date, size."""
    st = path.stat()
    fat_time, fat_date = fat_datetime(st.st_mtime)
    size = 0 if path.is_dir() else st.st_size
    if size > 0xffffffff:
        raise DriveError(ERR_INVALID)
    return struct.pack("<BHHI", dos_attr(path), fat_time, fat_date, size)


def _fcb_form(text, oem, pattern=False):
    """One name in 11-byte FCB form: stem space-padded to 8, extension
    space-padded to 3. In a pattern, '*' fills the rest of its part
    with '?' (the kernel hands patterns over already expanded to
    '????????.???', but accept both forms)."""
    stem, _, ext = oem.fold(text).partition(".")
    out = []
    for part, width in ((stem, 8), (ext, 3)):
        chars = []
        for ch in part:
            if pattern and ch == "*":
                chars.extend("?" * (width - len(chars)))
                break
            chars.append(ch)
        out.append("".join(chars)[:width].ljust(width))
    return "".join(out)


def dos_wildcard_match(pattern, name, oem):
    """DOS find matching is FCB matching: both sides are compared in
    the 11-byte padded form, where '?' also matches the padding — so
    '????????.???' matches 'HELLO.TXT'. A plain regex over the dotted
    forms gets that wrong (guest stage, 2026-12-17)."""
    pat = _fcb_form(pattern, oem, pattern=True)
    candidate = _fcb_form(name, oem)
    return all(p == "?" or p == c for p, c in zip(pat, candidate))


class Workspace:
    """One alias: a host folder plus its configured access mode."""

    is_cd = False

    def __init__(self, alias, path, mode, grants):
        self.alias = alias
        self.label = alias
        self.root = Path(path).resolve()
        self.mode = mode  # "read" or "write" from configuration
        self.grants = set(grants)  # roles explicitly granted this alias

    def visible_entries(self, directory, oem, *, creating=None):
        """(visible, hidden_count) for one directory listing.

        An entry is hidden when its name is not valid 8.3, when it is
        a link escaping the workspace (defensive; resolution below
        also confines), or when its case-folded name collides with a
        sibling's — DOS could not distinguish the pair, so both hide
        rather than inventing an alias (SPEC D2 rejected aliasing).
        """
        try:
            entries = list(os.scandir(directory))
        except OSError:
            raise DriveError(ERR_PATH_NOT_FOUND)
        folded = {}
        for entry in entries:
            folded.setdefault(oem.fold(entry.name), []).append(entry)
        if creating is not None and len(folded.get(oem.fold(creating), ())) > 1:
            # An ambiguous name must not be reinterpreted as a new file.
            raise DriveError(ERR_DENIED)
        visible = []
        hidden = 0
        for entry in entries:
            if not oem.valid(entry.name):
                hidden += 1
            elif len(folded[oem.fold(entry.name)]) > 1:
                hidden += 1
            elif entry.is_symlink() and not self._confined(Path(entry.path)):
                hidden += 1
            else:
                visible.append(entry)
        return visible, hidden

    def count_hidden(self, oem):
        """Whole-tree hidden count, reported by ATTACH as a snapshot."""
        total = 0
        for dirpath, dirnames, filenames in os.walk(self.root):
            _, hidden = self.visible_entries(Path(dirpath), oem)
            total += hidden
            # Do not descend into hidden directories; DOS cannot see
            # them, and their contents are unreachable either way.
            visible_dirs = {
                e.name for e in self.visible_entries(Path(dirpath), oem)[0] if e.is_dir()
            }
            dirnames[:] = [d for d in dirnames if d in visible_dirs]
        return total

    def _confined(self, resolved):
        try:
            resolved.resolve().relative_to(self.root)
            return True
        except (ValueError, OSError):
            return False

    def resolve(self, rel_components, oem, must_exist=True):
        """Resolve DOS path components to a confined host path.

        Components arrive already split on backslashes. Matching is
        case-insensitive against the visible entries, so a hidden or
        colliding name resolves as not found, exactly as DOS sees it.
        """
        current = self.root
        last = len(rel_components) - 1
        for index, comp in enumerate(rel_components):
            if not current.is_dir():
                raise DriveError(ERR_PATH_NOT_FOUND)
            visible, _ = self.visible_entries(current, oem)
            match = None
            for entry in visible:
                if oem.fold(entry.name) == oem.fold(comp):
                    match = Path(entry.path)
                    break
            if match is None:
                if must_exist:
                    # A missing intermediate is a path error; a missing
                    # final component is a file error (DOS semantics).
                    if index == last:
                        raise DriveError(ERR_NOT_FOUND)
                    raise DriveError(ERR_PATH_NOT_FOUND)
                return current / comp
            current = match
        if not self._confined(current):
            raise DriveError(ERR_DENIED)
        return current

    def resolve_for_create(self, rel_components, oem):
        """Resolve a path whose final component may not exist yet."""
        parent = self.resolve(rel_components[:-1], oem)
        if not parent.is_dir():
            raise DriveError(ERR_PATH_NOT_FOUND)
        final = rel_components[-1]
        visible, _ = self.visible_entries(parent, oem, creating=final)
        for entry in visible:
            if oem.fold(entry.name) == oem.fold(final):
                return Path(entry.path), True
        candidate = parent / final
        if candidate.exists() or not self._confined(candidate):
            raise DriveError(ERR_DENIED)
        return candidate, False


class IsoWorkspace:
    """One CD-ROM alias backed by a read-only ISO 9660 image (SPEC §6.2)."""

    is_cd = True
    MAX_ISO_DIRS = 4096

    def __init__(self, alias, path, grants, *, iso=None):
        self.alias = alias
        self.root = Path(path).resolve()
        self.mode = "read"  # CD images are always read-only
        self.grants = set(grants)
        self.iso = iso
        self.label = (iso.volume_id if iso is not None and iso.volume_id else alias)

    def bind(self):
        """Open a fresh IsoImage for one ATTACH mapping (allows live image swap)."""
        iso = IsoImage(self.root)
        return IsoWorkspace(self.alias, self.root, self.grants, iso=iso)

    def visible_entries(self, directory, oem):
        entries = self.iso.list_dir(directory)
        folded = {}
        for entry in entries:
            folded.setdefault(oem.fold(entry.name), []).append(entry)
        visible = []
        hidden = 0
        for entry in entries:
            if not oem.valid(entry.name) or len(folded[oem.fold(entry.name)]) > 1:
                hidden += 1
            else:
                visible.append(entry)
        return visible, hidden

    def count_hidden(self, oem):
        total = 0
        visited = set()
        stack = [self.iso.root]
        while stack:
            cur = stack.pop()
            if cur.lba in visited:
                continue
            if len(visited) >= self.MAX_ISO_DIRS:
                break
            visited.add(cur.lba)
            visible, hidden = self.visible_entries(cur, oem)
            total += hidden
            for entry in visible:
                if entry.is_dir and entry.lba not in visited:
                    stack.append(entry)
        return total

    def resolve(self, rel_components, oem):
        current = self.iso.root
        last = len(rel_components) - 1
        for index, comp in enumerate(rel_components):
            if not current.is_dir:
                raise DriveError(ERR_PATH_NOT_FOUND)
            visible, _ = self.visible_entries(current, oem)
            match = None
            target_key = oem.fold(comp)
            for entry in visible:
                if oem.fold(entry.name) == target_key:
                    match = entry
                    break
            if match is None:
                if index == last:
                    raise DriveError(ERR_NOT_FOUND)
                raise DriveError(ERR_PATH_NOT_FOUND)
            current = match
        return current

    def resolve_for_create(self, rel_components, oem):
        raise DriveError(ERR_WRITE_PROTECTED)


def counted(body, offset=0, *, final=True):
    """Candidate 2 S fields carry a little-endian u16 byte count."""
    if offset + 2 > len(body):
        raise DriveError(ERR_INVALID)
    start = offset + 2
    end = start + struct.unpack_from("<H", body, offset)[0]
    if end > len(body) or (final and end != len(body)):
        raise DriveError(ERR_INVALID)
    return body[start:end], end


def parse_path(body, oem, offset=0, pattern=False, *, final=True):
    """Read a P field (counted string, at most 126 bytes) from a body.

    Returns (components, next_offset). The empty path denotes the
    workspace root and yields no components; every other shape is
    validated here so no verb re-implements the guard: relative only,
    no traversal, no device names, no embedded NUL, valid components.
    With pattern=True (DFIND only), the final component may also carry
    the wildcard characters * and ?, per the contract.
    """
    raw, end = counted(body, offset, final=final)
    if len(raw) > MAX_PATH:
        raise DriveError(ERR_INVALID)
    try:
        text = raw.decode(oem.codec)
    except UnicodeDecodeError:
        raise DriveError(ERR_INVALID)
    if "\x00" in text:
        raise DriveError(ERR_INVALID)
    if text == "":
        return [], end
    if text.startswith("\\") or (len(text) > 1 and text[1] == ":"):
        raise DriveError(ERR_DENIED)  # absolute names are policy-blocked
    components = text.split("\\")
    for index, comp in enumerate(components):
        if comp in ("", ".", ".."):
            raise DriveError(ERR_DENIED)  # traversal / malformed
        if is_device_component(comp):
            raise DriveError(ERR_DENIED)
        if pattern and index == len(components) - 1:
            stripped = comp.replace("*", "A").replace("?", "A")
            if not oem.valid(stripped):
                raise DriveError(ERR_DENIED)
        elif not oem.valid(comp):
            raise DriveError(ERR_DENIED)
    return components, end


def pack_string(text, codec="ascii"):
    raw = text.encode(codec)
    return struct.pack("<H", len(raw)) + raw


# --- Session state ---

class Mapping:
    """One attached alias within a session."""

    def __init__(self, mapping_id, workspace):
        self.id = mapping_id
        self.workspace = workspace
        self.handles = {}  # handle id -> open file record
        self.cursors = {}  # cursor id -> find state
        self.cursor_order = []  # LRU order, oldest first


class Session:
    def __init__(self, server, conn, peer):
        self.server = server
        self.conn = conn
        self.peer = peer
        self.role = None
        self.mappings = {}  # mapping id -> Mapping
        self.next_handle = 1
        self.next_cursor = 1
        self.next_request = 1  # binary-phase request IDs start at 1
        self.rx_frames = 0
        self.tx_frames = 0
        self.last_op = 0       # opcode of the most recent request
        self.last_reply = None  # (opcode, request ID, status) sent
        self.bulk = False      # set by CAPS: licenses MORE sequences

    # -- low-level IO --

    def read_exact(self, count):
        data = b""
        while len(data) < count:
            chunk = self.conn.recv(count - len(data))
            if not chunk:
                raise FramingError("stream closed mid-frame")
            data += chunk
        return data

    def read_line(self):
        line = b""
        while not line.endswith(b"\r\n"):
            chunk = self.conn.recv(1)
            if not chunk:
                raise FramingError("stream closed during line phase")
            line += chunk
            if len(line) > LINE_LIMIT:
                raise FramingError("line over the 160-byte cap")
        return line

    def send_line(self, text):
        self.conn.sendall(text.encode("ascii") + b"\r\n")

    # -- session phases --

    def run(self):
        try:
            self.conn.sendall(BANNER)
            self.line_phase()
            self.binary_phase()
        except Exception as exc:
            # Never include arbitrary exception text from control lines or keys.
            detail = str(exc) if isinstance(exc, FramingError) else ""
            if isinstance(exc, OSError):
                detail = f"errno={exc.errno}"
            self.server.audit(
                f"SESSION END {type(exc).__name__}: {detail} "
                f"last_req={self.next_request - 1} "
                f"last_op={self.last_op:02X} "
                f"last_reply={self.last_reply} "
                f"rx={self.rx_frames} tx={self.tx_frames}")
        finally:
            self.close_all()
            try:
                self.conn.close()
            except OSError:
                pass

    def ascii_line(self):
        try:
            return self.read_line().decode("ascii").strip()
        except UnicodeDecodeError:
            raise FramingError("non-ASCII control line") from None

    def line_phase(self):
        # AUTH: exactly one attempt. The key identifies the role by
        # matching a configured profile; a mismatch closes the session
        # so a wrong key learns nothing beyond the refusal itself.
        line = self.ascii_line()
        parts = line.split(" ")
        role = None
        if len(parts) == 3 and parts[0] == "AUTH" and parts[1] == "test":
            role = self.server.authenticate(parts[2])
        if role is None:
            self.send_line("530 Login incorrect")
            raise FramingError("authentication refused")
        self.role = role
        self.send_line("200 Accepted")

        line = self.ascii_line()
        if line != "ROLE":
            raise FramingError("expected ROLE")
        self.send_line(f"200 {self.role}")

        line = self.ascii_line()
        parts = line.split(" ")
        if len(parts) != 5 or parts[0] != "DRIVE" or parts[1] != "1":
            raise FramingError("expected DRIVE 1")
        try:
            major, _minor, codepage = int(parts[2]), int(parts[3]), int(parts[4])
        except ValueError:
            raise FramingError("malformed DRIVE 1")
        if major not in ACCEPT_DOS_MAJOR or codepage not in ACCEPT_CODEPAGES:
            self.send_line("550 Unsupported DOS version or code page")
            raise FramingError("unsupported DRIVE 1 parameters")
        self.oem = OEM[codepage]
        self.send_line("200 DRIVE 1")

    def send_frame(self, opcode, kind, mapping_id, status, req_id,
                   body, flags=0):
        out = HEADER.pack(FRAME_MAGIC, FRAME_VERSION, opcode, kind,
                          mapping_id, status, req_id,
                          len(body), flags) + body
        self.conn.sendall(out)
        self.tx_frames += 1
        self.last_reply = (opcode, req_id, status)
        self.server.note_tx()

    def binary_phase(self):
        while True:
            header = self.read_exact(HEADER.size)
            magic, version, opcode, kind, mapping_id, status, req_id, \
                body_len, reserved = HEADER.unpack(header)
            if magic != FRAME_MAGIC or version != FRAME_VERSION:
                raise FramingError("bad magic or version")
            if kind != KIND_REQUEST or status != 0:
                raise FramingError("malformed request header")
            # Header byte 14 is the bulk amendment's Flags byte and
            # byte 15 stays reserved: only the MORE bit may ever be
            # set, and only where the amendment allows it (checked
            # in bulk_write_frames and the reply framing below).
            flags = reserved & 0xFF
            if reserved >> 8 or flags & ~FLAG_MORE:
                raise FramingError("reserved header bits set")
            if body_len > MAX_BODY or mapping_id > 4:
                raise FramingError("body or mapping out of range")
            if req_id != self.next_request:
                raise FramingError("request ID out of sequence")
            body = self.read_exact(body_len) if body_len else b""
            self.next_request += 1
            self.rx_frames += 1
            self.last_op = opcode
            self.server.note_rx()
            if flags & FLAG_MORE:
                reply_body, reply_status = self.bulk_write_frames(
                    opcode, mapping_id, req_id, body)
            else:
                reply_body, reply_status = self.dispatch(
                    opcode, mapping_id, body)
            if reply_status != 0:
                # All errors have empty bodies, and an error frame
                # replaces any bulk sequence outright (amendment §3).
                self.send_frame(opcode, KIND_ERROR, mapping_id,
                                reply_status, req_id, b"")
            elif (opcode == OP_DREAD and self.bulk
                    and len(body) == 10
                    and struct.unpack_from("<H", body, 8)[0] > MAX_CHUNK):
                self.send_bulk_read(opcode, mapping_id, req_id, reply_body)
            else:
                self.send_frame(opcode, KIND_SUCCESS, mapping_id, 0,
                                req_id, reply_body)

    def send_bulk_read(self, opcode, mapping_id, req_id, data):
        # One request answered by a frame sequence: full 512-byte
        # frames carry MORE, the final frame clears it — and the
        # final frame may itself be a full 512 (exact multiple) or
        # empty (EOF), because MORE clear is the terminator either
        # way, so no sentinel frame is ever needed.
        chunks = [data[i:i + MAX_BODY]
                  for i in range(0, len(data), MAX_BODY)] or [b""]
        for index, chunk in enumerate(chunks):
            flags = FLAG_MORE if index < len(chunks) - 1 else 0
            self.send_frame(opcode, KIND_SUCCESS, mapping_id, 0,
                            req_id, chunk, flags)

    def bulk_write_frames(self, opcode, mapping_id, req_id, first_body):
        """Reassemble one bulk DWRITE from its frame sequence.

        The first frame carries the 10-byte request prefix plus the
        first data chunk; continuations carry data only, all under
        the first frame's request ID. The sequence is validated as
        it arrives — a stream that desynchronizes here can never be
        trusted again, so every violation is a framing error and
        closes the connection, per the amendment.
        """
        if opcode != OP_DWRITE or not self.bulk:
            raise FramingError("MORE outside a negotiated bulk write")
        if len(first_body) != MAX_BODY:
            raise FramingError("non-final bulk frame is not a full frame")
        _handle, _offset, count = struct.unpack("<IIH", first_body[:10])
        if not 1 <= count <= MAX_BULK:
            raise FramingError("bulk write count out of range")
        delivered = len(first_body) - 10
        if delivered > count:
            raise FramingError("bulk write overruns its declared count")
        parts = [first_body[10:]]
        more = True  # the first frame's MORE brought us here
        while delivered < count:
            header = self.read_exact(HEADER.size)
            magic, version, op2, kind, map2, status, rid2, \
                body_len, reserved = HEADER.unpack(header)
            flags = reserved & 0xFF
            if (magic != FRAME_MAGIC or version != FRAME_VERSION
                    or kind != KIND_REQUEST or status != 0
                    or reserved >> 8 or flags & ~FLAG_MORE
                    or op2 != opcode or map2 != mapping_id
                    or rid2 != req_id or body_len > MAX_BODY):
                raise FramingError(
                    "bulk continuation does not continue the request")
            chunk = self.read_exact(body_len) if body_len else b""
            self.rx_frames += 1
            self.server.note_rx()
            delivered += len(chunk)
            if delivered > count:
                raise FramingError(
                    "bulk write overruns its declared count")
            more = bool(flags & FLAG_MORE)
            if more and len(chunk) != MAX_BODY:
                raise FramingError(
                    "non-final bulk frame is not a full frame")
            if not more and delivered != count:
                raise FramingError(
                    "bulk write delivered fewer bytes than declared")
            parts.append(chunk)
        if more:
            # A MORE frame that completes the declared count promises
            # bytes the request never declared: the totals can never
            # reconcile, so this is a framing error, not a short write.
            raise FramingError("bulk write ends on a MORE frame")
        return self.dispatch(opcode, mapping_id,
                             first_body[:10] + b"".join(parts))

    def close_all(self):
        for mapping in self.mappings.values():
            for record in mapping.handles.values():
                fh = record.get("file")
                if fh is not None:
                    try:
                        fh.close()
                    except OSError:
                        pass
        self.mappings.clear()

    # -- helpers shared by verbs --

    def mapping(self, mapping_id, for_attach=False):
        if for_attach:
            if mapping_id != 0:
                raise DriveError(ERR_INVALID)
            return None
        mapping = self.mappings.get(mapping_id)
        if mapping is None:
            raise DriveError(ERR_INVALID)
        return mapping

    def writable(self, mapping):
        """Effective write permission: role ceiling x workspace mode."""
        return (self.role == "publisher"
                and mapping.workspace.mode == "write")

    def require_writable(self, mapping):
        if not self.writable(mapping):
            raise DriveError(ERR_WRITE_PROTECTED)

    def get_handle(self, mapping, handle_id):
        record = mapping.handles.get(handle_id)
        if record is None:
            raise DriveError(ERR_STALE_HANDLE)
        return record

    # -- verb dispatch --

    def dispatch(self, opcode, mapping_id, body):
        handler = {
            OP_ATTACH: self.op_attach,
            OP_DETACH: self.op_detach,
            OP_HEALTH: self.op_health,
            OP_CAPS: self.op_caps,
            OP_DOPEN: self.op_dopen,
            OP_DCREATE: self.op_dcreate,
            OP_DREAD: self.op_dread,
            OP_DWRITE: self.op_dwrite,
            OP_DSEEK: self.op_dseek,
            OP_DCLOSE: self.op_dclose,
            OP_DSTAT: self.op_dstat,
            OP_DFIND: self.op_dfind,
            OP_DMKDIR: self.op_mkdir,
            OP_DRMDIR: self.op_rmdir,
            OP_DREN: self.op_rename,
            OP_DDEL: self.op_delete,
            OP_DATTR: self.op_attr,
            OP_DFREE: self.op_free,
            OP_DSECTOR: self.op_dsector,
            OP_DCDINFO: self.op_dcdinfo,
        }.get(opcode)
        if handler is None:
            return b"", ERR_INVALID
        try:
            return handler(mapping_id, body), 0
        except DriveError as err:
            return b"", err.status
        except IsoFormatError as exc:
            self.server.audit(f"ISO_FORMAT op={opcode:02X} {exc}")
            return b"", ERR_READ_FAULT
        except OSError as exc:
            self.server.audit(f"STORAGE op={opcode:02X} errno={exc.errno}")
            return b"", storage_error(exc, ERR_GENERAL).status

    # -- session verbs --

    def op_attach(self, mapping_id, body):
        self.mapping(mapping_id, for_attach=True)
        raw, _ = counted(body)
        try:
            alias = raw.decode("ascii").upper()
        except UnicodeDecodeError:
            raise DriveError(ERR_INVALID)
        workspace = self.server.workspaces.get(alias)
        if (not _ALIAS_RE.fullmatch(alias) or workspace is None
                or self.role not in workspace.grants):
            raise DriveError(ERR_DENIED)  # unknown or ungranted alias
        if len(self.mappings) >= 4:
            raise DriveError(ERR_TOO_MANY)
        if workspace.is_cd:
            try:
                workspace = workspace.bind()
            except (IsoFormatError, OSError) as exc:
                self.server.audit(f"ATTACH_ISO_FAIL alias={alias} {type(exc).__name__}")
                raise DriveError(ERR_READ_FAULT)
        new_id = next(i for i in range(1, 5) if i not in self.mappings)
        mapping = Mapping(new_id, workspace)
        hidden = workspace.count_hidden(self.oem)
        self.mappings[new_id] = mapping
        writable = 1 if self.writable(mapping) else 0
        self.server.audit(f"ATTACH role={self.role} alias={alias} "
                          f"mapping={new_id} writable={writable} cd={int(workspace.is_cd)}")
        return (struct.pack("<BBI", new_id, writable, hidden)
                + pack_string(workspace.label))

    def op_detach(self, mapping_id, body):
        mapping = self.mapping(mapping_id)
        if body:
            raise DriveError(ERR_INVALID)
        if mapping.handles:
            raise DriveError(ERR_DENIED)  # refuse UNMAP with live handles
        del self.mappings[mapping_id]
        self.server.audit(f"DETACH role={self.role} "
                          f"alias={mapping.workspace.alias} mapping={mapping_id}")
        return b""

    def op_health(self, mapping_id, body):
        if mapping_id != 0 or body:
            raise DriveError(ERR_INVALID)
        return self.server.health_line().encode("ascii")

    def op_caps(self, mapping_id, body):
        if mapping_id != 0 or body:
            raise DriveError(ERR_INVALID)
        # Bit 0 (BULK) is the only capability this build offers.
        # Negotiating it is what licenses MORE sequences on this
        # session; a classic peer never sends CAPS and never sees a
        # flagged frame, which is what keeps the amendment invisible
        # to sessions that did not ask for it.
        self.bulk = True
        return struct.pack("<I", 1)

    # -- file verbs --

    def _open(self, mapping, path, access, create_action=None, attr=0):
        """Shared DOPEN/DCREATE core. Returns (handle_id, meta, taken).

        taken is None for a plain open. create_action is the DOS
        extended-open action byte for DCREATE.
        """
        if access not in (0, 1, 2):
            raise DriveError(ERR_INVALID)
        components, _ = parse_path(path, self.oem)
        if mapping.workspace.is_cd:
            if create_action is not None:
                # Extended open on a CD can only open an existing file read-only.
                low = create_action & 0x0F
                high = create_action >> 4
                if low == 2 or access != 0:
                    raise DriveError(ERR_WRITE_PROTECTED)
                try:
                    target = mapping.workspace.resolve(components, self.oem)
                except DriveError as err:
                    if err.status == ERR_NOT_FOUND and high == 1:
                        raise DriveError(ERR_WRITE_PROTECTED)
                    raise
                if low == 0:
                    raise DriveError(ERR_EXISTS)
                if low != 1:
                    raise DriveError(ERR_INVALID)
            else:
                target = mapping.workspace.resolve(components, self.oem)
                if access != 0:
                    raise DriveError(ERR_WRITE_PROTECTED)
            if target.is_dir:
                raise DriveError(ERR_DENIED)
            handle_id = self.next_handle
            self.next_handle += 1
            mapping.handles[handle_id] = {
                "iso_entry": target, "access": 0,
            }
            return handle_id, target.metadata(), 1
        if create_action is None:
            target = mapping.workspace.resolve(components, self.oem)
            exists = True
        else:
            target, exists = mapping.workspace.resolve_for_create(components, self.oem)
        if exists and target.is_dir():
            raise DriveError(ERR_DENIED)
        taken = 1
        if create_action is not None:
            if not exists:
                if (create_action >> 4) == 0:
                    raise DriveError(ERR_NOT_FOUND)
                if (create_action >> 4) != 1:
                    raise DriveError(ERR_INVALID)
                self.require_writable(mapping)
                target.parent.mkdir(parents=True, exist_ok=True)
                target.touch()
                taken = 2
            else:
                low = create_action & 0x0F
                if low == 0:
                    raise DriveError(ERR_EXISTS)
                if low == 2:
                    self.require_writable(mapping)
                    with open(target, "wb"):
                        pass
                    taken = 3
                elif low != 1:
                    raise DriveError(ERR_INVALID)
        if access != 0:
            self.require_writable(mapping)
        mode = "rb" if access == 0 else "r+b"
        try:
            # Return the OS short count directly, without retaining unwritten
            # bytes in a Python buffer for a later implicit retry.
            handle_file = open(target, mode, buffering=0)
        except FileNotFoundError:
            raise DriveError(ERR_NOT_FOUND)
        except PermissionError:
            raise DriveError(ERR_DENIED)
        except IsADirectoryError:
            raise DriveError(ERR_DENIED)
        try:
            meta = metadata(target)
        except Exception:
            handle_file.close()
            raise
        handle_id = self.next_handle
        self.next_handle += 1
        mapping.handles[handle_id] = {
            "file": handle_file, "access": access,
        }
        return handle_id, meta, taken

    def op_dopen(self, mapping_id, body):
        mapping = self.mapping(mapping_id)
        if len(body) < 1:
            raise DriveError(ERR_INVALID)
        handle_id, meta, _ = self._open(mapping, body[1:], body[0])
        return struct.pack("<I", handle_id) + meta

    def op_dcreate(self, mapping_id, body):
        mapping = self.mapping(mapping_id)
        if len(body) < 3:
            raise DriveError(ERR_INVALID)
        access, action, _attr = body[0], body[1], body[2]
        if action & 0xCC or (action & 0x0F) > 2 or (action >> 4) > 1:
            raise DriveError(ERR_INVALID)  # reject unassigned action bits
        handle_id, meta, taken = self._open(
            mapping, body[3:], access, create_action=action)
        return struct.pack("<I", handle_id) + meta + struct.pack("<B", taken)

    def op_dread(self, mapping_id, body):
        mapping = self.mapping(mapping_id)
        if len(body) != 10:
            raise DriveError(ERR_INVALID)
        handle_id, offset, count = struct.unpack("<IIH", body)
        # A negotiated bulk session may ask for up to MAX_BULK in
        # one request; the reply framing (single frame vs sequence)
        # is binary_phase's concern, not the verb's.
        limit = MAX_BULK if getattr(self, "bulk", False) else MAX_CHUNK
        if not 1 <= count <= limit or offset + count > 0xffffffff:
            raise DriveError(ERR_INVALID)
        record = self.get_handle(mapping, handle_id)
        if record["access"] == 1:
            raise DriveError(ERR_DENIED)
        try:
            iso_entry = record.get("iso_entry")
            if iso_entry is not None:
                data = mapping.workspace.iso.read_file(iso_entry, offset, count)
            else:
                record["file"].seek(offset)
                data = record["file"].read(count)
        except OSError:
            raise DriveError(ERR_READ_FAULT)
        if self.server.log_ops:
            # Per-op tracing is opt-in: at 502 bytes a frame this
            # floods fast, but it names the exact offset where a
            # long transfer stops delivering.
            self.server.audit(f"DREAD map={mapping_id} off={offset} "
                              f"count={count} -> {len(data)}")
        return data

    def op_dwrite(self, mapping_id, body):
        mapping = self.mapping(mapping_id)
        if len(body) < 10:
            raise DriveError(ERR_INVALID)
        handle_id, offset, count = struct.unpack("<IIH", body[:10])
        data = body[10:]
        # Bulk sequences arrive here already reassembled by
        # binary_phase, so the body is the whole declared payload;
        # the count bound is the only classic limit that widens.
        limit = MAX_BULK if getattr(self, "bulk", False) else MAX_CHUNK
        if count > limit or len(data) != count or offset + count > 0xffffffff:
            raise DriveError(ERR_INVALID)
        self.require_writable(mapping)
        record = self.get_handle(mapping, handle_id)
        if record["access"] == 0:
            raise DriveError(ERR_DENIED)
        try:
            if count == 0:
                # A zero-count write sets the length to the offset,
                # truncating or zero-extending (contract section 4).
                record["file"].truncate(offset)
                record["file"].flush()
                return struct.pack("<H", 0)
            record["file"].seek(offset)
            written = record["file"].write(data)
            record["file"].flush()
            if written == 0:
                raise DriveError(ERR_DISK_FULL)
            self.server.audit(f"WRITE role={self.role} "
                              f"alias={mapping.workspace.alias} "
                              f"bytes={written}")
            return struct.pack("<H", written)
        except DriveError:
            raise
        except OSError as exc:
            raise storage_error(exc, ERR_WRITE_FAULT) from exc

    def op_dseek(self, mapping_id, body):
        mapping = self.mapping(mapping_id)
        if len(body) != 8:
            raise DriveError(ERR_INVALID)
        handle_id, displacement = struct.unpack("<Ii", body)
        record = self.get_handle(mapping, handle_id)
        # The contract's only seek is end-relative; the caller keeps
        # the SFT position, so this computes without moving anything.
        iso_entry = record.get("iso_entry")
        if iso_entry is not None:
            size = iso_entry.size
        else:
            size = os.fstat(record["file"].fileno()).st_size
        position = size + displacement
        if not 0 <= position <= 0xffffffff:
            raise DriveError(ERR_SEEK)
        return struct.pack("<I", position)

    def op_dclose(self, mapping_id, body):
        mapping = self.mapping(mapping_id)
        if len(body) != 5:
            raise DriveError(ERR_INVALID)
        handle_id, mode = struct.unpack("<IB", body)
        record = self.get_handle(mapping, handle_id)
        fh = record.get("file")
        if mode == 1:
            if fh is not None:
                fh.flush()
            return b""
        if mode != 0:
            raise DriveError(ERR_INVALID)
        if fh is not None:
            fh.close()
        del mapping.handles[handle_id]
        return b""

    def op_dstat(self, mapping_id, body):
        mapping = self.mapping(mapping_id)
        components, _ = parse_path(body, self.oem)
        target = mapping.workspace.resolve(components, self.oem)
        if mapping.workspace.is_cd:
            return target.metadata()
        return metadata(target)

    def op_dfind(self, mapping_id, body):
        mapping = self.mapping(mapping_id)
        if len(body) < 5:
            raise DriveError(ERR_INVALID)
        cursor_id, attr = struct.unpack("<IB", body[:5])
        if cursor_id == 0:
            components, _ = parse_path(body, self.oem, offset=5, pattern=True)
            if not components:
                raise DriveError(ERR_INVALID)
            *dir_components, pattern = components
            directory = mapping.workspace.resolve(dir_components, self.oem)
            is_dir = directory.is_dir if mapping.workspace.is_cd else directory.is_dir()
            if not is_dir:
                raise DriveError(ERR_PATH_NOT_FOUND)
            visible, _ = mapping.workspace.visible_entries(directory, self.oem)
            matches = []
            for entry in visible:
                entry_attr = (
                    entry.dos_attr() if mapping.workspace.is_cd else dos_attr(Path(entry.path))
                )
                # DOS find semantics: an entry carrying hidden, system
                # or directory bits surfaces only when the search
                # attributes ask for that class (flagged in Handoff).
                special = entry_attr & (ATTR_HIDDEN | ATTR_SYSTEM | ATTR_DIRECTORY)
                if special & ~attr:
                    continue
                if dos_wildcard_match(pattern, entry.name, self.oem):
                    matches.append(entry if mapping.workspace.is_cd else Path(entry.path))
            matches.sort(key=lambda p: self.oem.fold(p.name).encode(self.oem.codec))
            if len(mapping.cursors) >= 4:
                evicted = mapping.cursor_order.pop(0)
                del mapping.cursors[evicted]
            cursor_id = self.next_cursor
            self.next_cursor += 1
            mapping.cursors[cursor_id] = {"matches": matches, "index": 0}
            mapping.cursor_order.append(cursor_id)
        if body[:4] != bytes(4) and body[4:] != bytes(3):
            raise DriveError(ERR_INVALID)
        state = mapping.cursors.get(cursor_id)
        if state is None:
            raise DriveError(ERR_NO_MORE)  # exhausted or evicted search
        if cursor_id in mapping.cursor_order:
            mapping.cursor_order.remove(cursor_id)
            mapping.cursor_order.append(cursor_id)
        if state["index"] >= len(state["matches"]):
            del mapping.cursors[cursor_id]
            mapping.cursor_order.remove(cursor_id)
            raise DriveError(ERR_NO_MORE)
        found = state["matches"][state["index"]]
        state["index"] += 1
        meta = found.metadata() if mapping.workspace.is_cd else metadata(found)
        return (struct.pack("<I", cursor_id) + meta
                + pack_string(self.oem.fold(found.name), self.oem.codec))

    def _mutation_path(self, mapping, body, offset=0):
        self.require_writable(mapping)
        components, next_offset = parse_path(body, self.oem, offset=offset)
        if not components:
            raise DriveError(ERR_DENIED)  # the root itself is not mutable
        return components, next_offset

    def op_mkdir(self, mapping_id, body):
        mapping = self.mapping(mapping_id)
        components, _ = self._mutation_path(mapping, body)
        target, exists = mapping.workspace.resolve_for_create(components, self.oem)
        if exists:
            raise DriveError(ERR_EXISTS)
        target.mkdir()
        return b""

    def op_rmdir(self, mapping_id, body):
        mapping = self.mapping(mapping_id)
        components, _ = self._mutation_path(mapping, body)
        target = mapping.workspace.resolve(components, self.oem)
        if not target.is_dir():
            raise DriveError(ERR_PATH_NOT_FOUND)
        try:
            target.rmdir()
        except OSError:
            raise DriveError(ERR_DENIED)  # non-empty directory
        return b""

    def op_rename(self, mapping_id, body):
        mapping = self.mapping(mapping_id)
        self.require_writable(mapping)
        old_components, offset = parse_path(body, self.oem, final=False)
        new_components, _ = parse_path(body, self.oem, offset=offset)
        if not old_components or not new_components:
            raise DriveError(ERR_DENIED)
        source = mapping.workspace.resolve(old_components, self.oem)
        target, exists = mapping.workspace.resolve_for_create(new_components, self.oem)
        if exists:
            raise DriveError(ERR_EXISTS)
        source.rename(target)
        return b""

    def op_delete(self, mapping_id, body):
        mapping = self.mapping(mapping_id)
        components, _ = self._mutation_path(mapping, body)
        target = mapping.workspace.resolve(components, self.oem)
        if target.is_dir():
            raise DriveError(ERR_DENIED)
        target.unlink()
        self.server.audit(f"DELETE role={self.role} "
                          f"alias={mapping.workspace.alias}")
        return b""

    def op_attr(self, mapping_id, body):
        mapping = self.mapping(mapping_id)
        if len(body) < 2:
            raise DriveError(ERR_INVALID)
        mode, attr = body[0], body[1]
        components, _ = parse_path(body, self.oem, offset=2)
        target = mapping.workspace.resolve(components, self.oem)
        if mode == 0:
            if attr != 0:
                raise DriveError(ERR_INVALID)  # a get carries attr zero
            res = target.dos_attr() if mapping.workspace.is_cd else dos_attr(target)
            return struct.pack("<B", res)
        if mode != 1:
            raise DriveError(ERR_INVALID)
        self.require_writable(mapping)
        # Only the read-only bit has a host representation; the rest of
        # the requested byte is accepted and the resulting attribute is
        # recomputed from host state, as the contract's reply requires.
        try:
            if attr & ATTR_READONLY:
                os.chmod(target, 0o444)
            else:
                os.chmod(target, 0o644)
        except OSError:
            raise DriveError(ERR_GENERAL)
        return struct.pack("<B", dos_attr(target))

    def op_free(self, mapping_id, body):
        mapping = self.mapping(mapping_id)
        if body:
            raise DriveError(ERR_INVALID)
        if mapping.workspace.is_cd:
            total_clusters = min(mapping.workspace.iso.total_sectors, 0xFFFF)
            return struct.pack("<HHHH", 4, 0, 512, total_clusters)
        usage = shutil.disk_usage(mapping.workspace.root)
        # Synthesized geometry: 512-byte sectors, 8 per cluster. The
        # per-version clamps are an open review item in the contract;
        # values are clamped to the u16 fields with free <= total.
        cluster = 512 * 8
        total_clusters = min(usage.total // cluster, 0xFFFF)
        free_clusters = min(usage.free // cluster, total_clusters)
        return struct.pack("<HHHH", 8, free_clusters, 512, total_clusters)

    def op_dsector(self, mapping_id, body):
        """Phase 2 CD raw 2048-byte sector slice read (SPEC §6.2)."""
        mapping = self.mapping(mapping_id)
        if not mapping.workspace.is_cd or len(body) != 8:
            raise DriveError(ERR_INVALID)
        lba, offset, count = struct.unpack("<IHH", body)
        if not 1 <= count <= MAX_CHUNK or offset + count > ISO_SECTOR_SIZE:
            raise DriveError(ERR_INVALID)
        try:
            return mapping.workspace.iso.read_sector(lba, offset, count)
        except IndexError:
            raise DriveError(ERR_SEEK)
        except OSError:
            raise DriveError(ERR_READ_FAULT)

    def op_dcdinfo(self, mapping_id, body):
        """Phase 2 CD geometry & TOC metadata (SPEC §6.2)."""
        mapping = self.mapping(mapping_id)
        if not mapping.workspace.is_cd or body:
            raise DriveError(ERR_INVALID)
        total_sectors, first_track, last_track, leadout_lba, tracks = (
            mapping.workspace.iso.toc_info()
        )
        out = bytearray(
            struct.pack("<IBBIB", total_sectors, first_track, last_track, leadout_lba, len(tracks))
        )
        for track_no, adr_ctrl, start_lba in tracks:
            out += struct.pack("<BBI", track_no, adr_ctrl, start_lba)
        return bytes(out)


# --- Server ---

class DriveServer:
    def __init__(self, config):
        self.host = config.get("listen", "127.0.0.1")
        # Opt-in per-op audit tracing (DREAD offsets); off by
        # default because a bulk transfer is thousands of frames.
        self.log_ops = bool(config.get("log_ops", False))
        self.port = int(config.get("port", 8023))
        self.allow = set(config.get("allow", ["127.0.0.1"]))
        self.profiles = {}  # role -> key (kept in memory only)
        for role, key_file in config.get("profiles", {}).items():
            key = Path(key_file).read_text("ascii").strip()
            if not _KEY_RE.fullmatch(key):
                raise ValueError(f"profile {role}: not a 32-hex credential")
            self.profiles[role.lower()] = key.lower()
        self.workspaces = {}
        for alias, spec in config.get("workspaces", {}).items():
            alias = alias.upper()
            if not _ALIAS_RE.fullmatch(alias):
                raise ValueError(f"bad alias {alias}")
            grants = [g.lower() for g in spec.get("grants", [])]
            ws_type = spec.get("type", "dir").lower()
            if ws_type in ("iso", "cd"):
                self.workspaces[alias] = IsoWorkspace(alias, spec["path"], grants)
            else:
                self.workspaces[alias] = Workspace(
                    alias, spec["path"], spec.get("mode", "read"), grants)
        self.audit_path = config.get("audit_log")
        self._audit_lock = threading.Lock()
        self._counter_lock = threading.Lock()
        self._rx = 0
        self._tx = 0
        self._peak = 0
        self._active = 0
        self._sock = None
        self._thread = None
        self._stopping = threading.Event()

    # The allowlist is checked before authentication, per contract
    # section 1: an unlisted source never reaches the AUTH exchange.
    def authenticate(self, presented):
        if not _KEY_RE.fullmatch(presented):
            return None
        presented = presented.lower()
        for role, key in self.profiles.items():
            if secrets.compare_digest(presented, key):
                return role
        return None

    def note_rx(self):
        with self._counter_lock:
            self._rx += 1

    def note_tx(self):
        with self._counter_lock:
            self._tx += 1

    def health_line(self):
        with self._counter_lock:
            rx, tx, peak = self._rx, self._tx, self._peak
        # Host convention (contract section 4): rx/tx count application
        # frames modulo 65536, sampled before this reply; measurements
        # a host cannot have (driver, lease) report zero and claim
        # nothing about link quality.
        fields = [0, rx % 65536, tx % 65536, 0, 0, 0, min(peak, 16),
                  0, 0, 0, 0, 0, 0]
        return "200 H1" + "".join(f" {value:08X}" for value in fields) + "\r\n"

    def audit(self, message):
        if not self.audit_path:
            return
        stamp = time.strftime("%Y-%m-%dT%H:%M:%S")
        with self._audit_lock:
            try:
                with open(self.audit_path, "a", encoding="utf-8", errors="replace") as log:
                    log.write(f"{stamp} {message}\n")
            except OSError as exc:
                try:
                    print(f"audit unavailable errno={exc.errno} {ascii(message)}", file=sys.stderr)
                except OSError:
                    pass

    def start(self):
        self._sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self._sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        self._sock.bind((self.host, self.port))
        self._sock.listen(8)
        self._sock.settimeout(0.25)
        self.port = self._sock.getsockname()[1]
        self._thread = threading.Thread(target=self._serve, daemon=True)
        self._thread.start()
        return self

    def _serve(self):
        while not self._stopping.is_set():
            try:
                conn, addr = self._sock.accept()
            except socket.timeout:
                continue
            except OSError as exc:
                if self._stopping.is_set():
                    break
                self.audit(f"ACCEPT failed errno={exc.errno}")
                self._stopping.wait(0.25)
                continue
            # One request in flight at a time, answered immediately:
            # Nagle coalescing can only add delay here, never save
            # a segment worth sending.
            try:
                if addr[0] not in self.allow:
                    self.audit(f"REFUSED peer={addr[0]}")
                    conn.close()
                    continue
                conn.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
            except OSError as exc:
                self.audit(f"SETUP failed errno={exc.errno}")
                try:
                    conn.close()
                except OSError:
                    pass
                continue
            with self._counter_lock:
                self._active += 1
                self._peak = max(self._peak, self._active)
            threading.Thread(target=self._run_session,
                             args=(conn, addr), daemon=True).start()

    def _run_session(self, conn, addr):
        try:
            Session(self, conn, addr).run()
        finally:
            with self._counter_lock:
                self._active -= 1

    def stop(self):
        self._stopping.set()
        if self._sock is not None:
            try:
                self._sock.close()
            except OSError:
                pass
        if self._thread is not None:
            self._thread.join(timeout=2)


def main(argv):
    if len(argv) != 3 or argv[1] != "--config":
        print("usage: drive_server.py --config <config.json>")
        return 2
    config = json.loads(Path(argv[2]).read_text("utf-8"))
    server = DriveServer(config).start()
    print(f"FNDRIVE drive server on {server.host}:{server.port}")
    try:
        while True:
            time.sleep(3600)
    except KeyboardInterrupt:
        server.stop()
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
