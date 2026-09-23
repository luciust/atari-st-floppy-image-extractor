import os
import sys
import unittest
import shutil
import tempfile
import struct

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from atari_st_extractor.st_engine import (
    STFloppyImage, decode_atari_string, msa_to_st_raw, unpack_msa_track
)

def create_mock_st_image(filename):
    sector_size = 512
    total_sectors = 1440
    sectors_per_track = 9
    num_heads = 2
    reserved_sectors = 1
    num_fats = 2
    sectors_per_fat = 5
    root_entries = 224
    sectors_per_cluster = 2

    disk = bytearray(total_sectors * sector_size)

    bpb = struct.pack("<HBHBHHBHHHH",
                      sector_size,
                      sectors_per_cluster,
                      reserved_sectors,
                      num_fats,
                      root_entries,
                      total_sectors,
                      0xF9,
                      sectors_per_fat,
                      sectors_per_track,
                      num_heads,
                      0)
    disk[11:11+len(bpb)] = bpb

    fat1_offset = reserved_sectors * sector_size
    fat2_offset = (reserved_sectors + sectors_per_fat) * sector_size
    root_offset = (reserved_sectors + num_fats * sectors_per_fat) * sector_size
    root_size_sectors = (root_entries * 32 + sector_size - 1) // sector_size
    data_offset = root_offset + root_size_sectors * sector_size

    def set_fat12(fat_data, cluster, value):
        offset = (cluster * 3) // 2
        if cluster % 2 == 0:
            fat_data[offset] = value & 0xFF
            fat_data[offset + 1] = (fat_data[offset + 1] & 0xF0) | ((value >> 8) & 0x0F)
        else:
            fat_data[offset] = (fat_data[offset] & 0x0F) | ((value & 0x0F) << 4)
            fat_data[offset + 1] = (value >> 4) & 0xFF

    fat = bytearray(sectors_per_fat * sector_size)
    set_fat12(fat, 0, 0xFF9)
    set_fat12(fat, 1, 0xFFF)

    # File 1: "README.TXT"
    file1_data = b"Hello Atari ST World!\nThis is a test file extracted from .st image.\n"
    file1_cluster = 2
    set_fat12(fat, file1_cluster, 0xFFF)

    c2_offset = data_offset + (file1_cluster - 2) * sectors_per_cluster * sector_size
    disk[c2_offset:c2_offset+len(file1_data)] = file1_data

    # Directory 1: "GAMES", cluster 3
    dir1_cluster = 3
    set_fat12(fat, dir1_cluster, 0xFFF)

    # Subfile: "DEMO.PRG", cluster 4
    file2_data = b"\x00\x01\x02\x03Atari ST Executable PRG binary demo content..."
    file2_cluster = 4
    set_fat12(fat, file2_cluster, 0xFFF)

    c4_offset = data_offset + (file2_cluster - 2) * sectors_per_cluster * sector_size
    disk[c4_offset:c4_offset+len(file2_data)] = file2_data

    # Subfile 2: "NOTES.DOC", cluster 5
    file3_data = b"Some Atari ST documentation in notes.doc inside games directory.\n"
    file3_cluster = 5
    set_fat12(fat, file3_cluster, 0xFFF)

    c5_offset = data_offset + (file3_cluster - 2) * sectors_per_cluster * sector_size
    disk[c5_offset:c5_offset+len(file3_data)] = file3_data

    def make_entry(name, ext, attr, cluster, size):
        name_bytes = name.ljust(8).encode('ascii')
        ext_bytes = ext.ljust(3).encode('ascii')
        return struct.pack("<8s3sBBBHHHHHHHI",
                           name_bytes, ext_bytes, attr, 0, 0,
                           0, 0, 0, 0, 0x4B00, 0x5501, cluster, size)

    c3_offset = data_offset + (dir1_cluster - 2) * sectors_per_cluster * sector_size
    disk[c3_offset:c3_offset+32] = make_entry(".", "", 0x10, dir1_cluster, 0)
    disk[c3_offset+32:c3_offset+64] = make_entry("..", "", 0x10, 0, 0)
    disk[c3_offset+64:c3_offset+96] = make_entry("DEMO", "PRG", 0x20, file2_cluster, len(file2_data))
    disk[c3_offset+96:c3_offset+128] = make_entry("NOTES", "DOC", 0x20, file3_cluster, len(file3_data))

    disk[fat1_offset:fat1_offset+len(fat)] = fat
    disk[fat2_offset:fat2_offset+len(fat)] = fat

    disk[root_offset:root_offset+32] = make_entry("README", "TXT", 0x20, file1_cluster, len(file1_data))
    disk[root_offset+32:root_offset+64] = make_entry("GAMES", "", 0x10, dir1_cluster, 0)

    with open(filename, "wb") as f:
        f.write(disk)


class TestAtariSTExtractor(unittest.TestCase):

    def setUp(self):
        self.temp_dir = tempfile.mkdtemp()
        self.st_path = os.path.join(self.temp_dir, "test.st")
        create_mock_st_image(self.st_path)

    def tearDown(self):
        shutil.rmtree(self.temp_dir)

    def test_st_parsing(self):
        img = STFloppyImage(self.st_path)
        self.assertEqual(img.format_type, "ST")
        self.assertEqual(img.total_sectors, 1440)
        self.assertEqual(img.sectors_per_track, 9)
        self.assertEqual(img.num_heads, 2)

    def test_root_directory_listing(self):
        img = STFloppyImage(self.st_path)
        entries = img.list_root()
        names = [e["name"] for e in entries]
        self.assertIn("README.TXT", names)
        self.assertIn("GAMES", names)

    def test_subdir_listing(self):
        img = STFloppyImage(self.st_path)
        entries = img.list_root()
        games_dir = next(e for e in entries if e["name"] == "GAMES")
        sub_entries = img.list_subdir(games_dir["cluster"])
        sub_names = [e["name"] for e in sub_entries]
        self.assertIn("DEMO.PRG", sub_names)
        self.assertIn("NOTES.DOC", sub_names)

    def test_file_extraction(self):
        img = STFloppyImage(self.st_path)
        entries = img.list_root()
        readme = next(e for e in entries if e["name"] == "README.TXT")
        
        dest_file = os.path.join(self.temp_dir, "README.TXT")
        img.extract_file(readme["cluster"], readme["size"], dest_file)
        
        self.assertTrue(os.path.exists(dest_file))
        with open(dest_file, "r") as f:
            content = f.read()
        self.assertIn("Hello Atari ST World!", content)

    def test_recursive_extraction(self):
        img = STFloppyImage(self.st_path)
        extract_out = os.path.join(self.temp_dir, "extracted")
        count = img.extract_directory_recursive(0, extract_out)
        self.assertEqual(count, 3) # README.TXT, DEMO.PRG, NOTES.DOC
        self.assertTrue(os.path.exists(os.path.join(extract_out, "README.TXT")))
        self.assertTrue(os.path.exists(os.path.join(extract_out, "GAMES", "DEMO.PRG")))
        self.assertTrue(os.path.exists(os.path.join(extract_out, "GAMES", "NOTES.DOC")))

    def test_atari_character_decoding(self):
        raw_bytes = b"H\x84ll\x94 Atari \x9E"
        decoded = decode_atari_string(raw_bytes)
        self.assertEqual(decoded, "Hällö Atari ß")

    def test_previews(self):
        img = STFloppyImage(self.st_path)
        entries = img.list_root()
        readme = next(e for e in entries if e["name"] == "README.TXT")
        
        txt_prev = img.generate_text_preview(readme["cluster"], readme["size"])
        self.assertIn("Hello Atari ST World!", txt_prev)

        hex_prev = img.generate_hex_preview(readme["cluster"], readme["size"])
        self.assertIn("00000000", hex_prev)


if __name__ == "__main__":
    unittest.main()
