import os
import struct
import datetime

# Atari ST TOS Extended Character Set Mapping (CP990 / GEMDOS extended character map to Unicode)
ATARI_ST_CHARMAP = {
    0x80: 'Ç', 0x81: 'ü', 0x82: 'é', 0x83: 'â', 0x84: 'ä', 0x85: 'à', 0x86: 'å', 0x87: 'ç',
    0x88: 'ê', 0x89: 'ë', 0x8A: 'è', 0x8B: 'ï', 0x8C: 'î', 0x8D: 'ì', 0x8E: 'Ä', 0x8F: 'Å',
    0x90: 'É', 0x91: 'æ', 0x92: 'Æ', 0x93: 'ô', 0x94: 'ö', 0x95: 'ò', 0x96: 'û', 0x97: 'ù',
    0x98: 'ÿ', 0x99: 'Ö', 0x9A: 'Ü', 0x9B: '¢', 0x9C: '£', 0x9D: '¥', 0x9E: 'ß', 0x9F: 'ƒ',
    0xA0: 'á', 0xA1: 'í', 0xA2: 'ó', 0xA3: 'ú', 0xA4: 'ñ', 0xA5: 'Ñ', 0xA6: 'ª', 0xA7: 'º',
    0xA8: '¿', 0xA9: '⌐', 0xAA: '¬', 0xAB: '½', 0xAC: '¼', 0xAD: '¡', 0xAE: '«', 0xAF: '»',
    0xB0: 'ã', 0xB1: 'õ', 0xB2: 'Ø', 0xB3: 'ø', 0xB4: 'œ', 0xB5: 'Œ', 0xB6: 'À', 0xB7: 'Ã',
    0xB8: 'Õ', 0xB9: '¨', 0xBA: '´', 0xBB: '†', 0xBC: '¶', 0xBD: '©', 0xBE: '®', 0xBF: '™',
    0xC0: 'ij',0xC1: 'IJ',0xC2: 'ℵ', 0xC3: 'ℵ', 0xC4: '∞', 0xC5: 'α', 0xC6: 'β', 0xC7: 'Γ',
    0xC8: 'π', 0xC9: 'Σ', 0xCA: 'σ', 0xCB: 'µ', 0xCC: 'τ', 0xCD: 'Φ', 0xCE: 'Θ', 0xCF: 'Ω',
    0xD0: 'δ', 0xD1: '∞', 0xD2: '∅', 0xD3: '∈', 0xD4: '∩', 0xD5: '≡', 0xD6: '±', 0xD7: '≥',
    0xD8: '≤', 0xD9: '⌠', 0xDA: '⌡', 0xDB: '÷', 0xDC: '≈', 0xDD: '°', 0xDE: '∙', 0xDF: '·',
    0xE0: '√', 0xE1: 'ⁿ', 0xE2: '²', 0xE3: '³', 0xE4: '¯', 0xE5: '─', 0xE6: '│', 0xE7: '┌',
    0xE8: '┐', 0xE9: '└', 0xEA: '┘', 0xEB: '├', 0xEC: '┤', 0xED: '┬', 0xEE: '┴', 0xEF: '┼',
    0xF0: '═', 0xF1: '║', 0xF2: '╒', 0xF3: '╓', 0xF4: '╔', 0xF5: '╕', 0xF6: '╖', 0xF7: '╗',
    0xF8: '╘', 0xF9: '╙', 0xFA: '╚', 0xFB: '╛', 0xFC: '╜', 0xFD: '╝', 0xFE: '╞', 0xFF: '╟'
}

def decode_atari_string(b_string):
    """Convert bytes with Atari ST extended characters into a Python string."""
    res = []
    for b in b_string:
        if b < 128:
            res.append(chr(b))
        elif b in ATARI_ST_CHARMAP:
            res.append(ATARI_ST_CHARMAP[b])
        else:
            res.append(chr(b))
    return "".join(res)


ATARI_ST_REVERSE_CHARMAP = {}
for _code, _ch in ATARI_ST_CHARMAP.items():
    if _ch not in ATARI_ST_REVERSE_CHARMAP:
        ATARI_ST_REVERSE_CHARMAP[_ch] = _code

VALID_FAT_ASCII = set("ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789!#$%&'()-@^_`{}~")


def _encode_fat_chars(text):
    """Encode string into uppercase FAT12/GEMDOS-compatible bytes, tracking if modified."""
    out = bytearray()
    modified = False
    for ch in text:
        up = ch.upper()
        if up in VALID_FAT_ASCII:
            if up != ch and ch.lower() != ch.upper():
                # Case folding alone is standard 8.3 normalization
                pass
            out.append(ord(up))
        elif ch in ATARI_ST_REVERSE_CHARMAP:
            out.append(ATARI_ST_REVERSE_CHARMAP[ch])
        elif up in ATARI_ST_REVERSE_CHARMAP:
            out.append(ATARI_ST_REVERSE_CHARMAP[up])
            modified = True
        elif ch in (" ", "."):
            modified = True
        else:
            out.append(ord("_"))
            modified = True
    return bytes(out), modified


def format_83_filename(raw_name, raw_ext):
    """Format 8-byte name and 3-byte extension into an 8.3 display filename."""
    name_str = decode_atari_string(raw_name).rstrip()
    ext_str = decode_atari_string(raw_ext).rstrip()
    return f"{name_str}.{ext_str}" if ext_str else name_str


def to_fat_83_name(filename, existing_names=None):
    """
    Convert a host filename into valid FAT12 8.3 raw bytes and display name.

    Returns (raw_name_8, raw_ext_3, display_name, exact_83).
    """
    clean = os.path.basename(filename.rstrip("/\\"))
    if not clean or clean in (".", ".."):
        raise ValueError(f"Invalid filename for Atari ST image: {filename!r}")

    modified = False
    if clean.startswith("."):
        modified = True
        stripped = clean.lstrip(".")
        if "." in stripped:
            stem, ext = stripped.rsplit(".", 1)
        else:
            stem, ext = stripped, ""
    elif "." in clean:
        stem, ext = clean.rsplit(".", 1)
    else:
        stem, ext = clean, ""

    raw_stem, stem_mod = _encode_fat_chars(stem)
    raw_ext, ext_mod = _encode_fat_chars(ext)
    if stem_mod or ext_mod:
        modified = True

    if not raw_stem:
        raw_stem = b"FILE"
        modified = True

    if len(raw_stem) > 8 or len(raw_ext) > 3:
        modified = True

    base8 = raw_stem[:8]
    ext3 = raw_ext[:3]

    # Guard against FAT deleted (0xE5) or end-of-dir (0x00) marker in first byte
    if base8[0] in (0x00, 0xE5):
        base8 = b"_" + base8[1:]
        modified = True

    existing_upper = {n.upper() for n in existing_names} if existing_names else set()

    def _finalize(s_bytes, e_bytes):
        rn = s_bytes.ljust(8, b" ")
        re_ = e_bytes.ljust(3, b" ")
        return rn, re_, format_83_filename(rn, re_)

    raw_name, raw_ext_padded, display = _finalize(base8, ext3)

    if modified and existing_upper and display.upper() in existing_upper:
        idx = 1
        while True:
            suffix = f"~{idx}".encode("ascii")
            prefix_len = max(1, 8 - len(suffix))
            cand_stem = raw_stem[:prefix_len] + suffix
            if cand_stem[0] in (0x00, 0xE5):
                cand_stem = b"_" + cand_stem[1:]
            raw_name, raw_ext_padded, display = _finalize(cand_stem, ext3)
            if display.upper() not in existing_upper:
                break
            idx += 1

    return raw_name, raw_ext_padded, display, (not modified)


def _datetime_to_fat(dt=None):
    """Encode a datetime into FAT12 (time_val, date_val) 16-bit integers."""
    if dt is None:
        dt = datetime.datetime.now()
    year = min(2107, max(1980, dt.year))
    time_val = ((dt.hour & 0x1F) << 11) | ((dt.minute & 0x3F) << 5) | ((dt.second // 2) & 0x1F)
    date_val = (((year - 1980) & 0x7F) << 9) | ((dt.month & 0x0F) << 5) | (dt.day & 0x1F)
    return time_val, date_val


def _pack_dir_entry(raw_name, raw_ext, attr, cluster, size, dt=None):
    """Pack a 32-byte FAT12 directory entry."""
    time_val, date_val = _datetime_to_fat(dt)
    return struct.pack(
        "<8s3sBBBHHHHHHHI",
        raw_name, raw_ext, attr, 0, 0,
        0, 0, 0, 0,
        time_val, date_val, cluster, size
    )

def unpack_msa_track(compressed_data, expected_len):
    """Decompress a single MSA track using Run-Length Encoding (RLE)."""
    if len(compressed_data) == expected_len:
        return compressed_data
    
    unpacked = bytearray()
    i = 0
    data_len = len(compressed_data)
    while i < data_len and len(unpacked) < expected_len:
        b = compressed_data[i]
        if b == 0xE5: # RLE Marker byte in MSA format
            if i + 3 < data_len:
                val = compressed_data[i+1]
                count = (compressed_data[i+2] << 8) | compressed_data[i+3]
                unpacked.extend(bytes([val]) * count)
                i += 4
            else:
                unpacked.append(b)
                i += 1
        else:
            unpacked.append(b)
            i += 1
    return bytes(unpacked[:expected_len])

def msa_to_st_raw(msa_bytes):
    """Convert a Magic Shadow Archiver (.MSA) image to raw sector .ST bytes."""
    if len(msa_bytes) < 10:
        raise ValueError("Invalid MSA image: file too small")
    magic, spt, sides, start_track, end_track = struct.unpack(">HHHHH", msa_bytes[:10])
    if magic != 0x0E0F:
        raise ValueError(f"Invalid MSA header magic (expected 0x0E0F, got {hex(magic)})")
    
    num_sides = sides + 1
    sector_size = 512
    track_size = spt * sector_size
    
    total_tracks = (end_track - start_track + 1)
    total_sectors = total_tracks * num_sides * spt
    st_data = bytearray(total_sectors * sector_size)
    
    offset = 10
    for track in range(start_track, end_track + 1):
        for side in range(num_sides):
            if offset + 2 > len(msa_bytes):
                break
            track_len = (msa_bytes[offset] << 8) | msa_bytes[offset + 1]
            offset += 2
            raw_track_compressed = msa_bytes[offset:offset+track_len]
            offset += track_len
            
            raw_track = unpack_msa_track(raw_track_compressed, track_size)
            
            st_sector_offset = (track * num_sides + side) * spt * sector_size
            if st_sector_offset + len(raw_track) <= len(st_data):
                st_data[st_sector_offset:st_sector_offset+len(raw_track)] = raw_track
            
    return bytes(st_data)


class STFloppyImage:
    """Class representing an Atari ST Floppy Disk Image (.st or .msa)."""

    STANDARD_720KB_GEOMETRY = {
        "sector_size": 512,
        "sectors_per_cluster": 2,
        "reserved_sectors": 1,
        "num_fats": 2,
        "root_entries": 224,
        "total_sectors": 1440,
        "media_descriptor": 0xF9,
        "sectors_per_fat": 5,
        "sectors_per_track": 9,
        "num_heads": 2,
    }

    def __init__(self, filepath_or_bytes, filename="disk.st"):
        self.filename = os.path.basename(filename)
        if isinstance(filepath_or_bytes, (str, os.PathLike)):
            self.filepath = os.fspath(filepath_or_bytes)
            self.filename = os.path.basename(self.filepath)
            with open(self.filepath, "rb") as f:
                raw_input = f.read()
        else:
            self.filepath = filename
            raw_input = filepath_or_bytes

        # Detect MSA format vs ST format
        if len(raw_input) >= 10 and raw_input[:2] == b'\x0E\x0F':
            self.format_type = "MSA"
            self.data = bytearray(msa_to_st_raw(raw_input))
        else:
            self.format_type = "ST"
            self.data = bytearray(raw_input)

        self.parse_bpb()

    @classmethod
    def create_empty_720kb(cls, filepath=None):
        """Create a formatted empty 720KB (DS/DD, 80 tracks, 9 SPT) .st floppy image."""
        g = cls.STANDARD_720KB_GEOMETRY
        sector_size = g["sector_size"]
        total_sectors = g["total_sectors"]
        disk = bytearray(total_sectors * sector_size)

        # Standard Atari ST / FAT12 boot sector header + 24-bit serial
        disk[0:3] = b"\xEB\x3C\x90"
        disk[3:8] = b"ATARI"
        serial = os.urandom(3)
        if serial == b"\x00\x00\x00":
            serial = b"\x19\x85\x01"
        disk[8:11] = serial

        bpb = struct.pack(
            "<HBHBHHBHHH",
            sector_size,
            g["sectors_per_cluster"],
            g["reserved_sectors"],
            g["num_fats"],
            g["root_entries"],
            total_sectors,
            g["media_descriptor"],
            g["sectors_per_fat"],
            g["sectors_per_track"],
            g["num_heads"],
        )
        disk[11:11 + len(bpb)] = bpb

        # Ensure big-endian 16-bit boot checksum != 0x1234 (non-executable data disk)
        words = struct.unpack(">256H", disk[:512])
        if sum(words) & 0xFFFF == 0x1234:
            disk[509] ^= 0x01

        # Initialize FAT1 and FAT2 with media descriptor & end-of-chain marker
        fat_init = bytes([g["media_descriptor"], 0xFF, 0xFF])
        for fat_idx in range(g["num_fats"]):
            fat_offset = (g["reserved_sectors"] + fat_idx * g["sectors_per_fat"]) * sector_size
            disk[fat_offset:fat_offset + 3] = fat_init

        if filepath is not None:
            filepath_str = os.fspath(filepath)
            parent = os.path.dirname(os.path.abspath(filepath_str))
            if parent:
                os.makedirs(parent, exist_ok=True)
            with open(filepath_str, "wb") as f:
                f.write(disk)
            return cls(filepath_str)

        return cls(disk, filename="blank_720k.st")

    def parse_bpb(self):
        """Parse BIOS Parameter Block from boot sector or auto-detect geometry."""
        file_size = len(self.data)
        self.sector_size = 512
        
        valid_bpb = False
        if len(self.data) >= 30:
            bpb = self.data[11:28]
            sec_size, sec_per_cluster, res_sec, num_fats, root_entries, total_sec, media_desc, sec_per_fat, sec_per_track, num_heads = struct.unpack("<HBHBHHBHHH", bpb)
            
            if sec_size == 512 and 1 <= sec_per_cluster <= 8 and 1 <= num_fats <= 2 and sec_per_fat > 0 and num_heads in (1, 2) and sec_per_track in range(8, 20):
                self.sector_size = sec_size
                self.sectors_per_cluster = sec_per_cluster
                self.reserved_sectors = res_sec
                self.num_fats = num_fats
                self.root_entries = root_entries
                self.total_sectors = total_sec if total_sec > 0 else (file_size // 512)
                self.sectors_per_fat = sec_per_fat
                self.sectors_per_track = sec_per_track
                self.num_heads = num_heads
                valid_bpb = True

        if not valid_bpb:
            self._auto_detect_geometry()

        self.fat_start = self.reserved_sectors * self.sector_size
        self.root_start = self.fat_start + (self.num_fats * self.sectors_per_fat * self.sector_size)
        self.root_sectors = (self.root_entries * 32 + self.sector_size - 1) // self.sector_size
        self.data_start = self.root_start + (self.root_sectors * self.sector_size)
        self.total_clusters = (len(self.data) - self.data_start) // (self.sectors_per_cluster * self.sector_size)

    def _auto_detect_geometry(self):
        """Fallback geometry detection based on total image size."""
        file_size = len(self.data)
        self.sector_size = 512
        self.reserved_sectors = 1
        self.num_fats = 2
        
        if file_size <= 368640: # 360KB Single Sided
            self.sectors_per_track = 9
            self.num_heads = 1
            self.sectors_per_cluster = 1
            self.root_entries = 112
            self.sectors_per_fat = 3
        elif file_size <= 737280: # 720KB Double Sided
            self.sectors_per_track = 9
            self.num_heads = 2
            self.sectors_per_cluster = 2
            self.root_entries = 224
            self.sectors_per_fat = 5
        elif file_size <= 819200: # 800KB Double Sided (10 sec/track)
            self.sectors_per_track = 10
            self.num_heads = 2
            self.sectors_per_cluster = 2
            self.root_entries = 224
            self.sectors_per_fat = 5
        elif file_size <= 901120: # 880KB Double Sided (11 sec/track)
            self.sectors_per_track = 11
            self.num_heads = 2
            self.sectors_per_cluster = 2
            self.root_entries = 224
            self.sectors_per_fat = 5
        elif file_size <= 1474560: # 1.44MB High Density
            self.sectors_per_track = 18
            self.num_heads = 2
            self.sectors_per_cluster = 2
            self.root_entries = 224
            self.sectors_per_fat = 9
        else: # Large or custom floppy disk
            self.sectors_per_track = 9
            self.num_heads = 2
            self.sectors_per_cluster = 2
            self.root_entries = 224
            self.sectors_per_fat = 5
            
        self.total_sectors = file_size // 512

    def get_geometry_desc(self):
        """Return human-readable summary of disk capacity and parameters."""
        cap_kb = len(self.data) // 1024
        side_desc = "Single-Sided" if self.num_heads == 1 else "Double-Sided"
        tracks = self.total_sectors // (self.num_heads * self.sectors_per_track)
        return f"{cap_kb} KB ({side_desc}, {tracks} Tracks, {self.num_heads} Heads, {self.sectors_per_track} SPT)"

    def get_fat_entry(self, cluster):
        """Read 12-bit cluster value from File Allocation Table."""
        fat_offset = self.fat_start + (cluster * 3) // 2
        if fat_offset + 1 >= len(self.data):
            return 0xFFF
        val = self.data[fat_offset] | (self.data[fat_offset + 1] << 8)
        if cluster % 2 == 0:
            return val & 0x0FFF
        else:
            return (val >> 4) & 0x0FFF

    def read_cluster_chain(self, start_cluster):
        """Traverse FAT12 linked cluster list for a file or directory."""
        clusters = []
        curr = start_cluster
        visited = set()
        while 2 <= curr < 0xFF0:
            if curr in visited:
                break
            visited.add(curr)
            clusters.append(curr)
            next_c = self.get_fat_entry(curr)
            if next_c >= 0xFF8 or next_c == 0 or next_c == curr:
                break
            curr = next_c
        return clusters

    def read_cluster_data(self, cluster):
        """Read raw bytes of a data cluster."""
        offset = self.data_start + (cluster - 2) * self.sectors_per_cluster * self.sector_size
        length = self.sectors_per_cluster * self.sector_size
        return self.data[offset:offset+length]

    def read_file_bytes(self, start_cluster, size):
        """Read full file content given starting cluster and size."""
        if start_cluster == 0 and size == 0:
            return b""
        clusters = self.read_cluster_chain(start_cluster)
        buf = bytearray()
        for c in clusters:
            buf.extend(self.read_cluster_data(c))
        return bytes(buf[:size])

    def parse_directory_entries(self, raw_bytes):
        """Parse array of 32-byte FAT directory entries."""
        entries = []
        for i in range(0, len(raw_bytes), 32):
            chunk = raw_bytes[i:i+32]
            if len(chunk) < 32:
                break
            first_byte = chunk[0]
            if first_byte == 0x00: # End of dir entries marker
                break
            if first_byte == 0xE5: # Deleted file marker
                continue

            attr = chunk[11]
            if attr & 0x08: # Volume label
                continue

            raw_name = chunk[0:8]
            raw_ext = chunk[8:11]

            name_str = decode_atari_string(raw_name).rstrip()
            ext_str = decode_atari_string(raw_ext).rstrip()

            filename = name_str
            if ext_str:
                filename += "." + ext_str

            start_cluster = struct.unpack("<H", chunk[26:28])[0]
            size = struct.unpack("<I", chunk[28:32])[0]
            is_dir = bool(attr & 0x10)

            # Date & Time parsing
            time_val = struct.unpack("<H", chunk[22:24])[0]
            date_val = struct.unpack("<H", chunk[24:26])[0]

            sec = (time_val & 0x1F) * 2
            minute = (time_val >> 5) & 0x3F
            hour = (time_val >> 11) & 0x1F

            day = date_val & 0x1F
            month = (date_val >> 5) & 0x0F
            year = 1980 + ((date_val >> 9) & 0x7F)

            try:
                dt_str = f"{year:04d}-{month:02d}-{day:02d} {hour:02d}:{minute:02d}"
            except Exception:
                dt_str = "1980-01-01 00:00"

            attr_str = ""
            if attr & 0x01: attr_str += "R"
            if attr & 0x02: attr_str += "H"
            if attr & 0x04: attr_str += "S"
            if attr & 0x10: attr_str += "D"
            if attr & 0x20: attr_str += "A"
            if not attr_str: attr_str = "NORM"

            entries.append({
                "name": filename,
                "raw_name": raw_name,
                "raw_ext": raw_ext,
                "is_dir": is_dir,
                "attr": attr,
                "attr_str": attr_str,
                "cluster": start_cluster,
                "size": size,
                "datetime": dt_str
            })
        return entries

    def list_root(self):
        """Get file entries in the root directory."""
        raw_root = self.data[self.root_start:self.root_start + (self.root_sectors * self.sector_size)]
        return self.parse_directory_entries(raw_root)

    def list_subdir(self, cluster):
        """Get file entries in a subdirectory starting at cluster."""
        clusters = self.read_cluster_chain(cluster)
        buf = bytearray()
        for c in clusters:
            buf.extend(self.read_cluster_data(c))
        return self.parse_directory_entries(buf)

    def extract_file(self, start_cluster, size, dest_path):
        """Extract a single file to dest_path on host filesystem."""
        data = self.read_file_bytes(start_cluster, size)
        os.makedirs(os.path.dirname(os.path.abspath(dest_path)), exist_ok=True)
        with open(dest_path, "wb") as f:
            f.write(data)
        return len(data)

    def extract_directory_recursive(self, cluster, dest_dir, progress_cb=None):
        """Extract a directory and all subdirectories recursively."""
        os.makedirs(dest_dir, exist_ok=True)
        entries = self.list_subdir(cluster) if cluster != 0 else self.list_root()
        count = 0
        for entry in entries:
            if entry["name"] in (".", ".."):
                continue
            target_path = os.path.join(dest_dir, entry["name"])
            if entry["is_dir"]:
                count += self.extract_directory_recursive(entry["cluster"], target_path, progress_cb)
            else:
                self.extract_file(entry["cluster"], entry["size"], target_path)
                count += 1
                if progress_cb:
                    progress_cb(entry["name"], count)
        return count

    def generate_hex_preview(self, start_cluster, size, max_bytes=4096):
        """Generate formatted hex dump string for preview window."""
        raw_data = self.read_file_bytes(start_cluster, min(size, max_bytes))
        lines = []
        for offset in range(0, len(raw_data), 16):
            chunk = raw_data[offset:offset+16]
            hex_part = " ".join(f"{b:02X}" for b in chunk).ljust(47)
            ascii_part = "".join(chr(b) if 32 <= b < 127 else "." for b in chunk)
            lines.append(f"{offset:08X}  {hex_part}  |{ascii_part}|")
        if size > max_bytes:
            lines.append(f"\n... [Truncated preview at {max_bytes} of {size} bytes] ...")
        return "\n".join(lines)

    def generate_text_preview(self, start_cluster, size, max_bytes=8192):
        """Generate decoded text preview string."""
        raw_data = self.read_file_bytes(start_cluster, min(size, max_bytes))
        text = decode_atari_string(raw_data)
        if size > max_bytes:
            text += f"\n\n... [Truncated preview at {max_bytes} of {size} bytes] ..."
        return text

    @property
    def cluster_size(self):
        """Size of a single data cluster in bytes."""
        return self.sectors_per_cluster * self.sector_size

    def _max_valid_cluster(self):
        """Highest cluster number addressable within both data area and FAT."""
        max_fat_entries = (self.sectors_per_fat * self.sector_size * 2) // 3
        return min(self.total_clusters + 1, max_fat_entries - 1)

    def get_free_clusters(self):
        """Return list of all unallocated cluster numbers in data area."""
        max_cluster = self._max_valid_cluster()
        return [c for c in range(2, max_cluster + 1) if self.get_fat_entry(c) == 0]

    def get_free_bytes(self):
        """Return remaining free space in bytes."""
        return len(self.get_free_clusters()) * self.cluster_size

    def get_total_data_bytes(self):
        """Return total usable data capacity in bytes."""
        max_cluster = self._max_valid_cluster()
        total = max(0, max_cluster - 1)
        return total * self.cluster_size

    def set_fat_entry(self, cluster, value):
        """Write 12-bit cluster value to all FAT copies."""
        if cluster < 0 or (cluster * 3) // 2 + 1 >= self.sectors_per_fat * self.sector_size:
            raise ValueError(f"Cluster {cluster} out of FAT bounds")
        value &= 0x0FFF
        for fat_idx in range(self.num_fats):
            fat_base = self.fat_start + fat_idx * self.sectors_per_fat * self.sector_size
            fat_offset = fat_base + (cluster * 3) // 2
            if cluster % 2 == 0:
                self.data[fat_offset] = value & 0xFF
                self.data[fat_offset + 1] = (self.data[fat_offset + 1] & 0xF0) | ((value >> 8) & 0x0F)
            else:
                self.data[fat_offset] = (self.data[fat_offset] & 0x0F) | ((value & 0x0F) << 4)
                self.data[fat_offset + 1] = (value >> 4) & 0xFF

    def _write_cluster_data(self, cluster, chunk):
        """Write up to one cluster of bytes, zero-padding any remainder."""
        csize = self.cluster_size
        offset = self.data_start + (cluster - 2) * csize
        if offset + csize > len(self.data):
            raise ValueError(f"Cluster {cluster} exceeds image size")
        padded = chunk[:csize].ljust(csize, b"\x00")
        self.data[offset:offset + csize] = padded

    def _allocate_clusters(self, count, free_clusters=None):
        """Allocate and link a chain of `count` clusters, returning their IDs."""
        if count == 0:
            return []
        if free_clusters is None:
            free_clusters = self.get_free_clusters()
        if len(free_clusters) < count:
            raise ValueError(
                f"Not enough free space on disk image "
                f"(need {count * self.cluster_size} B, have {len(free_clusters) * self.cluster_size} B)."
            )
        chosen = free_clusters[:count]
        for idx, c in enumerate(chosen):
            nxt = chosen[idx + 1] if idx + 1 < count else 0xFFF
            self.set_fat_entry(c, nxt)
        return chosen

    def _free_cluster_chain(self, start_cluster):
        """Mark all clusters in a chain as free (0x000)."""
        if start_cluster < 2:
            return
        for c in self.read_cluster_chain(start_cluster):
            self.set_fat_entry(c, 0)

    def _iter_dir_slot_offsets(self, dir_cluster):
        """Yield byte offsets of every 32-byte directory slot in dir_cluster."""
        if dir_cluster == 0:
            max_bytes = min(self.root_entries * 32, self.root_sectors * self.sector_size)
            for rel in range(0, max_bytes, 32):
                yield self.root_start + rel
        else:
            csize = self.cluster_size
            for c in self.read_cluster_chain(dir_cluster):
                base = self.data_start + (c - 2) * csize
                for rel in range(0, csize, 32):
                    yield base + rel

    def _scan_dir_for_slot(self, dir_cluster, raw_name, raw_ext):
        """
        Scan dir_cluster for an entry matching (raw_name, raw_ext) and the first free slot.

        Returns (existing_info, free_slot_offset) where existing_info is
        (slot_offset, attr, start_cluster, size) or None.
        """
        existing = None
        free_slot = None
        for slot_offset in self._iter_dir_slot_offsets(dir_cluster):
            first_byte = self.data[slot_offset]
            if first_byte == 0x00:
                if free_slot is None:
                    free_slot = slot_offset
                break
            if first_byte == 0xE5:
                if free_slot is None:
                    free_slot = slot_offset
                continue
            attr = self.data[slot_offset + 11]
            if attr & 0x08:
                continue
            if (
                self.data[slot_offset:slot_offset + 8] == raw_name
                and self.data[slot_offset + 8:slot_offset + 11] == raw_ext
            ):
                start_cluster = struct.unpack("<H", self.data[slot_offset + 26:slot_offset + 28])[0]
                size = struct.unpack("<I", self.data[slot_offset + 28:slot_offset + 32])[0]
                existing = (slot_offset, attr, start_cluster, size)
                break
        return existing, free_slot

    def _extend_subdir_for_slot(self, dir_cluster):
        """Append one zeroed cluster to a subdirectory and return its first slot offset."""
        chain = self.read_cluster_chain(dir_cluster)
        if not chain:
            raise ValueError(f"Invalid subdirectory cluster chain starting at {dir_cluster}")
        new_clusters = self._allocate_clusters(1)
        new_c = new_clusters[0]
        self._write_cluster_data(new_c, b"")
        self.set_fat_entry(chain[-1], new_c)
        return self.data_start + (new_c - 2) * self.cluster_size

    def _list_dir_names(self, dir_cluster):
        """Return list of entry names in dir_cluster excluding '.' and '..'."""
        entries = self.list_root() if dir_cluster == 0 else self.list_subdir(dir_cluster)
        return [e["name"] for e in entries if e["name"] not in (".", "..")]

    def write_file_bytes(self, filename, data, dir_cluster=0, dt=None, attr=0x20, overwrite=True):
        """
        Write bytes as a file into dir_cluster (0 for root).

        Returns the created/updated directory entry dict.
        """
        existing_names = self._list_dir_names(dir_cluster)
        raw_name, raw_ext, display_name, exact_83 = to_fat_83_name(filename, existing_names=existing_names)
        existing, free_slot = self._scan_dir_for_slot(dir_cluster, raw_name, raw_ext)

        if existing is not None:
            slot_offset, old_attr, old_cluster, _ = existing
            if not overwrite:
                raise FileExistsError(f"File '{display_name}' already exists in target directory.")
            if old_attr & 0x10:
                raise ValueError(f"Cannot overwrite directory '{display_name}' with a file.")
            old_clusters = self.read_cluster_chain(old_cluster) if old_cluster >= 2 else []
        else:
            slot_offset = free_slot
            old_cluster = 0
            old_clusters = []

        csize = self.cluster_size
        needed_clusters = (len(data) + csize - 1) // csize if len(data) > 0 else 0
        need_dir_extend = (existing is None and free_slot is None)

        if need_dir_extend and dir_cluster == 0:
            raise ValueError("Root directory is full (maximum entries reached).")

        free_clusters = self.get_free_clusters()
        available_after_free = len(free_clusters) + len(old_clusters)
        extra_dir_clusters = 1 if need_dir_extend else 0
        if available_after_free < needed_clusters + extra_dir_clusters:
            raise ValueError(
                f"Not enough free space on disk image for '{display_name}' "
                f"(need {(needed_clusters + extra_dir_clusters) * csize} B, "
                f"have {available_after_free * csize} B)."
            )

        if existing is not None and old_cluster >= 2:
            self._free_cluster_chain(old_cluster)

        if need_dir_extend:
            slot_offset = self._extend_subdir_for_slot(dir_cluster)

        allocated = self._allocate_clusters(needed_clusters)
        for idx, c in enumerate(allocated):
            chunk = data[idx * csize:(idx + 1) * csize]
            self._write_cluster_data(c, chunk)

        start_cluster = allocated[0] if allocated else 0
        packed = _pack_dir_entry(raw_name, raw_ext, attr, start_cluster, len(data), dt=dt)
        self.data[slot_offset:slot_offset + 32] = packed

        entries = self.list_root() if dir_cluster == 0 else self.list_subdir(dir_cluster)
        created = next((e for e in entries if e["name"] == display_name), None)
        return created or {
            "name": display_name,
            "raw_name": raw_name,
            "raw_ext": raw_ext,
            "is_dir": False,
            "attr": attr,
            "cluster": start_cluster,
            "size": len(data),
            "exact_83": exact_83,
        }

    def create_directory(self, dirname, parent_cluster=0, dt=None):
        """
        Create a subdirectory inside parent_cluster (0 for root), or return it if it already exists.
        """
        existing_names = self._list_dir_names(parent_cluster)
        raw_name, raw_ext, display_name, _ = to_fat_83_name(dirname, existing_names=existing_names)
        existing, free_slot = self._scan_dir_for_slot(parent_cluster, raw_name, raw_ext)

        if existing is not None:
            _, old_attr, old_cluster, _ = existing
            if not (old_attr & 0x10):
                raise ValueError(f"Cannot create directory '{display_name}': a file with that name exists.")
            entries = self.list_root() if parent_cluster == 0 else self.list_subdir(parent_cluster)
            return next(e for e in entries if e["name"] == display_name)

        need_dir_extend = (free_slot is None)
        if need_dir_extend and parent_cluster == 0:
            raise ValueError("Root directory is full (maximum entries reached).")

        free_clusters = self.get_free_clusters()
        needed = 2 if need_dir_extend else 1
        if len(free_clusters) < needed:
            raise ValueError("Not enough free space on disk image to create directory.")

        slot_offset = self._extend_subdir_for_slot(parent_cluster) if need_dir_extend else free_slot
        new_cluster = self._allocate_clusters(1)[0]
        self._write_cluster_data(new_cluster, b"")

        c_offset = self.data_start + (new_cluster - 2) * self.cluster_size
        dot_entry = _pack_dir_entry(b".       ", b"   ", 0x10, new_cluster, 0, dt=dt)
        dotdot_entry = _pack_dir_entry(b"..      ", b"   ", 0x10, parent_cluster, 0, dt=dt)
        self.data[c_offset:c_offset + 32] = dot_entry
        self.data[c_offset + 32:c_offset + 64] = dotdot_entry

        dir_entry = _pack_dir_entry(raw_name, raw_ext, 0x10, new_cluster, 0, dt=dt)
        self.data[slot_offset:slot_offset + 32] = dir_entry

        entries = self.list_root() if parent_cluster == 0 else self.list_subdir(parent_cluster)
        return next(e for e in entries if e["name"] == display_name)

    def resolve_directory(self, path, create=False):
        """Resolve an Atari ST path (e.g. '/GAMES/DEMOS') to its cluster (0 for root)."""
        if not path:
            return 0
        parts = [p for p in path.replace("\\", "/").split("/") if p and p != "."]
        cluster = 0
        for part in parts:
            entries = self.list_root() if cluster == 0 else self.list_subdir(cluster)
            raw_name, raw_ext, display_name, _ = to_fat_83_name(part)
            match = next(
                (
                    e for e in entries
                    if e["name"] not in (".", "..")
                    and (e["raw_name"] == raw_name and e["raw_ext"] == raw_ext or e["name"].upper() == part.upper())
                ),
                None,
            )
            if match is not None:
                if not match["is_dir"]:
                    raise ValueError(f"'{match['name']}' is a file, not a directory.")
                cluster = match["cluster"]
            elif create:
                created = self.create_directory(part, parent_cluster=cluster)
                cluster = created["cluster"]
            else:
                raise FileNotFoundError(f"Directory '{display_name}' not found in image.")
        return cluster

    def copy_host_file(self, host_path, dir_cluster=0, dest_name=None, overwrite=True):
        """Copy a single file from the host computer into dir_cluster."""
        host_path = os.fspath(host_path)
        if not os.path.isfile(host_path):
            raise FileNotFoundError(f"Host file not found: {host_path}")
        with open(host_path, "rb") as f:
            content = f.read()
        mtime = datetime.datetime.fromtimestamp(os.path.getmtime(host_path))
        target_name = dest_name or os.path.basename(host_path)
        return self.write_file_bytes(target_name, content, dir_cluster=dir_cluster, dt=mtime, overwrite=overwrite)

    def copy_host_path_recursive(self, host_path, dir_cluster=0, overwrite=True, progress_cb=None):
        """Copy a host file or directory tree recursively into dir_cluster. Returns file count."""
        host_path = os.path.abspath(os.fspath(host_path))
        if not os.path.exists(host_path):
            raise FileNotFoundError(f"Host path not found: {host_path}")

        if os.path.isfile(host_path):
            entry = self.copy_host_file(host_path, dir_cluster=dir_cluster, overwrite=overwrite)
            if progress_cb:
                progress_cb(entry["name"], 1)
            return 1

        if os.path.isdir(host_path):
            dir_name = os.path.basename(host_path.rstrip("/\\"))
            mtime = datetime.datetime.fromtimestamp(os.path.getmtime(host_path))
            dir_entry = self.create_directory(dir_name, parent_cluster=dir_cluster, dt=mtime)
            target_cluster = dir_entry["cluster"]
            count = 0
            for item in sorted(os.listdir(host_path), key=lambda s: s.lower()):
                item_path = os.path.join(host_path, item)
                count += self.copy_host_path_recursive(
                    item_path,
                    dir_cluster=target_cluster,
                    overwrite=overwrite,
                    progress_cb=progress_cb,
                )
            return count

        return 0

    def save(self, filepath=None):
        """Persist the image bytes to a .st file on disk."""
        target = os.fspath(filepath) if filepath is not None else self.filepath
        if not target:
            raise ValueError("Output filepath is required to save image.")
        if filepath is None and self.format_type != "ST":
            raise ValueError(
                f"Cannot overwrite {self.format_type} image '{self.filename}' in-place; save to a .st path instead."
            )
        parent = os.path.dirname(os.path.abspath(target))
        if parent:
            os.makedirs(parent, exist_ok=True)
        with open(target, "wb") as f:
            f.write(self.data)
        self.filepath = target
        self.filename = os.path.basename(target)
        self.format_type = "ST"
        return target
