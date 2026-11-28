import os
import sys
import unittest
import shutil
import tempfile
import struct
import subprocess
import asyncio

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from atari_st_extractor.st_engine import (
    STFloppyImage, decode_atari_string, msa_to_st_raw, unpack_msa_track, to_fat_83_name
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

    def test_create_empty_720kb_st_image(self):
        blank_path = os.path.join(self.temp_dir, "blank_720k.st")
        img = STFloppyImage.create_empty_720kb(blank_path)

        self.assertTrue(os.path.exists(blank_path))
        self.assertEqual(os.path.getsize(blank_path), 737280)
        self.assertEqual(img.format_type, "ST")
        self.assertEqual(img.total_sectors, 1440)
        self.assertEqual(img.sectors_per_track, 9)
        self.assertEqual(img.num_heads, 2)
        self.assertEqual(img.sectors_per_cluster, 2)
        self.assertEqual(img.list_root(), [])
        self.assertEqual(img.get_fat_entry(0), 0xFF9)
        self.assertEqual(img.get_fat_entry(1), 0xFFF)
        self.assertEqual(img.get_free_bytes(), img.get_total_data_bytes())

        # Boot checksum must not equal 0x1234 (non-executable empty floppy)
        words = struct.unpack(">256H", img.data[:512])
        self.assertNotEqual(sum(words) & 0xFFFF, 0x1234)

        reopened = STFloppyImage(blank_path)
        self.assertEqual(reopened.list_root(), [])
        self.assertEqual(reopened.get_geometry_desc(), "720 KB (Double-Sided, 80 Tracks, 2 Heads, 9 SPT)")

    def test_copy_host_files_and_folders_into_empty_image(self):
        blank_path = os.path.join(self.temp_dir, "work.st")
        img = STFloppyImage.create_empty_720kb(blank_path)

        src_dir = os.path.join(self.temp_dir, "host_src")
        sub_dir = os.path.join(src_dir, "games")
        os.makedirs(sub_dir)

        empty_file = os.path.join(src_dir, "empty.txt")
        with open(empty_file, "wb") as f:
            f.write(b"")

        big_payload = bytes((i % 251 for i in range(5000)))
        big_file = os.path.join(src_dir, "loader.prg")
        with open(big_file, "wb") as f:
            f.write(big_payload)

        long_a = os.path.join(sub_dir, "very_long_demo_name_1.txt")
        long_b = os.path.join(sub_dir, "very_long_demo_name_2.txt")
        with open(long_a, "wb") as f:
            f.write(b"Demo One Content")
        with open(long_b, "wb") as f:
            f.write(b"Demo Two Content")

        img.copy_host_file(empty_file)
        img.copy_host_file(big_file)
        copied = img.copy_host_path_recursive(sub_dir)
        self.assertEqual(copied, 2)
        img.save()

        reopened = STFloppyImage(blank_path)
        root_names = [e["name"] for e in reopened.list_root()]
        self.assertEqual(set(root_names), {"EMPTY.TXT", "LOADER.PRG", "GAMES"})

        empty_entry = next(e for e in reopened.list_root() if e["name"] == "EMPTY.TXT")
        self.assertEqual(empty_entry["cluster"], 0)
        self.assertEqual(empty_entry["size"], 0)
        self.assertEqual(reopened.read_file_bytes(empty_entry["cluster"], empty_entry["size"]), b"")

        loader_entry = next(e for e in reopened.list_root() if e["name"] == "LOADER.PRG")
        self.assertEqual(reopened.read_file_bytes(loader_entry["cluster"], loader_entry["size"]), big_payload)

        games_entry = next(e for e in reopened.list_root() if e["name"] == "GAMES")
        sub_entries = reopened.list_subdir(games_entry["cluster"])
        sub_map = {e["name"]: e for e in sub_entries if e["name"] not in (".", "..")}
        self.assertEqual(len(sub_map), 2)
        contents = {
            reopened.read_file_bytes(e["cluster"], e["size"])
            for e in sub_map.values()
        }
        self.assertEqual(contents, {b"Demo One Content", b"Demo Two Content"})

    def test_overwrite_and_subdir_expansion_and_errors(self):
        img = STFloppyImage.create_empty_720kb()

        # Write, then overwrite with larger and smaller data
        img.write_file_bytes("DATA.BIN", b"A" * 3000)
        free_after_first = img.get_free_bytes()
        img.write_file_bytes("DATA.BIN", b"B" * 500, overwrite=True)
        self.assertGreater(img.get_free_bytes(), free_after_first)
        entry = next(e for e in img.list_root() if e["name"] == "DATA.BIN")
        self.assertEqual(img.read_file_bytes(entry["cluster"], entry["size"]), b"B" * 500)

        with self.assertRaises(FileExistsError):
            img.write_file_bytes("DATA.BIN", b"C", overwrite=False)

        # Subdirectory expansion past 32 slots (1 cluster = 32 slots, including . and ..)
        sub = img.create_directory("MANY")
        for idx in range(35):
            img.write_file_bytes(f"F{idx:02d}.TXT", f"file-{idx}".encode("ascii"), dir_cluster=sub["cluster"])
        sub_entries = [e for e in img.list_subdir(sub["cluster"]) if e["name"] not in (".", "..")]
        self.assertEqual(len(sub_entries), 35)

        # Disk full error does not corrupt FAT
        free_before_fail = img.get_free_bytes()
        with self.assertRaises(ValueError):
            img.write_file_bytes("TOOBIG.BIN", b"X" * (free_before_fail + 2048))
        self.assertEqual(img.get_free_bytes(), free_before_fail)

    def test_to_fat_83_name_normalization(self):
        rn, re_, disp, exact = to_fat_83_name("readme.txt")
        self.assertEqual((rn, re_, disp, exact), (b"README  ", b"TXT", "README.TXT", True))

        _, _, disp1, exact1 = to_fat_83_name("my long file.txt", existing_names=set())
        self.assertFalse(exact1)
        _, _, disp2, _ = to_fat_83_name("my long file 2.txt", existing_names={disp1})
        self.assertNotEqual(disp1, disp2)

    def test_cli_create_and_add_and_extract_roundtrip(self):
        img_path = os.path.join(self.temp_dir, "cli_disk.st")
        src_file = os.path.join(self.temp_dir, "HELLO.TXT")
        with open(src_file, "wb") as f:
            f.write(b"Hello via CLI!")

        repo_root = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
        res = subprocess.run(
            [sys.executable, "-m", "atari_st_extractor.cli", img_path, "--create", "-a", src_file, "-d", "/DOCS"],
            cwd=repo_root,
            capture_output=True,
            text=True,
            check=True,
        )
        self.assertIn("Created empty 720 KB Atari ST image", res.stdout)
        self.assertIn("Copied 1 file(s)", res.stdout)
        self.assertTrue(os.path.exists(img_path))
        self.assertEqual(os.path.getsize(img_path), 737280)

        # Re-creating without --force must fail
        res_fail = subprocess.run(
            [sys.executable, "-m", "atari_st_extractor.cli", img_path, "--create"],
            cwd=repo_root,
            capture_output=True,
            text=True,
        )
        self.assertNotEqual(res_fail.returncode, 0)

        # List and extract roundtrip
        res_list = subprocess.run(
            [sys.executable, "-m", "atari_st_extractor.cli", img_path, "-l"],
            cwd=repo_root,
            capture_output=True,
            text=True,
            check=True,
        )
        self.assertIn("DOCS", res_list.stdout)
        self.assertIn("HELLO.TXT", res_list.stdout)

        out_dir = os.path.join(self.temp_dir, "cli_out")
        subprocess.run(
            [sys.executable, "-m", "atari_st_extractor.cli", img_path, "-x", "-o", out_dir],
            cwd=repo_root,
            capture_output=True,
            text=True,
            check=True,
        )
        with open(os.path.join(out_dir, "DOCS", "HELLO.TXT"), "rb") as f:
            self.assertEqual(f.read(), b"Hello via CLI!")

    def test_tui_create_empty_image_and_copy_in(self):
        try:
            from atari_st_extractor.tui import AtariSTExtractorApp
        except ImportError:
            self.skipTest("textual not installed in current python environment")

        host_file = os.path.join(self.temp_dir, "A_DEMO.PRG")
        with open(host_file, "wb") as f:
            f.write(b"PRG_DATA_1234")

        async def _run():
            app = AtariSTExtractorApp(initial_host_dir=self.temp_dir)
            async with app.run_test() as pilot:
                await pilot.pause()
                # F8 -> CreateEmptyImageModal (default blank_720k.st)
                await pilot.press("f8")
                await pilot.pause()
                await pilot.press("enter")
                await pilot.pause()

                created_st = os.path.join(self.temp_dir, "blank_720k.st")
                self.assertTrue(os.path.exists(created_st))
                self.assertEqual(os.path.getsize(created_st), 737280)
                self.assertIsNotNone(app.st_image)

                # Tab to host pane, select A_DEMO.PRG with Space, press F5 to copy into ST image
                await pilot.press("tab")
                await pilot.pause()
                host_table = app.query_one("#host_table")
                # Locate row for A_DEMO.PRG
                target_row = None
                for idx in range(host_table.row_count):
                    row = host_table.get_row_at(idx)
                    if "A_DEMO.PRG" in str(row[1]):
                        target_row = idx
                        break
                self.assertIsNotNone(target_row)
                host_table.move_cursor(row=target_row)
                await pilot.press("space")
                await pilot.pause()
                await pilot.press("f5")
                await pilot.pause()

                reopened = STFloppyImage(created_st)
                names = [e["name"] for e in reopened.list_root()]
                self.assertIn("A_DEMO.PRG", names)

        asyncio.run(_run())


if __name__ == "__main__":
    unittest.main()
