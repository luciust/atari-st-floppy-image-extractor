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

    def __init__(self, filepath_or_bytes, filename="disk.st"):
        self.filename = os.path.basename(filename)
        if isinstance(filepath_or_bytes, str):
            self.filepath = filepath_or_bytes
            self.filename = os.path.basename(filepath_or_bytes)
            with open(filepath_or_bytes, "rb") as f:
                raw_input = f.read()
        else:
            self.filepath = filename
            raw_input = filepath_or_bytes

        # Detect MSA format vs ST format
        if len(raw_input) >= 10 and raw_input[:2] == b'\x0E\x0F':
            self.format_type = "MSA"
            self.data = msa_to_st_raw(raw_input)
        else:
            self.format_type = "ST"
            self.data = raw_input

        self.parse_bpb()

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
