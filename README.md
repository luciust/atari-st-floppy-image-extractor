# 💾 Atari ST Floppy Image Extractor

**Atari ST Floppy Image Extractor** is a powerful Linux Console TUI (Terminal User Interface) and CLI application designed for browsing, inspecting, previewing, and extracting files from retro Atari ST floppy disk images (`.st` and `.msa`).

Built with Python and [Textual](https://textual.textualize.io/), it features a Midnight Commander-style dual-pane layout allowing side-by-side navigation of Atari ST disk image contents and your local Linux filesystem.

```
┌─────────────────────────────────────────────────────────────┬─────────────────────────────────────────────────────────────┐
│ 💾 ST Image: SPEED.ST [ST] — 720 KB (Double-Sided, 80 Track) │ 🐧 Linux Host Directory: /home/user/retro/extracted         │
├─────────────────────────────────────────────────────────────┼─────────────────────────────────────────────────────────────┤
│ Path: A:\GAMES\DEMOS                                        │ Path: /home/user/retro/extracted                            │
│ [ ] 📁 ..                                                   │ 📁 ..                                                       │
│ [*] 📄 AUTORUN.PRG       12,480 B  NORM  2   1989-11-12 14:02│ 📁 demos                                                    │
│ [ ] 📄 GRAPHICS.PI1      32,034 B  NORM  14  1990-03-15 10:11│ 📄 notes.txt                                                │
│ [ ] 📄 MUSIC.SND         45,120 B  NORM  46  1990-04-02 18:30│                                                             │
└─────────────────────────────────────────────────────────────┴─────────────────────────────────────────────────────────────┘
  F1 Help | F2 Open Image | F3 Preview | F4 Go to Host Dir | F5 Extract | F6 Extract All | F7 New Folder | Tab Switch Pane | F10 Quit
```

---

## ✨ Key Features

- **Dual-Pane TUI Layout**: Browse floppy disk contents on the left, local Linux target folder on the right.
- **Format Support**:
  - **.ST**: Raw sector floppy disk images (360KB SS/DD, 720KB DS/DD, 800KB, 880KB, 1.44MB HD).
  - **.MSA**: Magic Shadow Archiver images (with on-the-fly RLE track decompression).
- **Create Empty 720KB `.ST` Images (`F8` / `e` or `--create`)**: Format brand-new 720KB Double-Sided (80 tracks, 9 SPT, FAT12) Atari ST floppy images directly from the TUI or CLI.
- **Bidirectional Copy (`F5` / `c` or `--add`)**: Extract files from `.st`/`.msa` images to Linux, or copy files and folders from your computer into `.st` images (with automatic 8.3 GEMDOS filename mapping and subdirectory creation).
- **Subdirectory Navigation**: Full support for nested GEMDOS FAT12 directory trees and host Linux directory trees, plus creating folders inside `.st` images (`F9` / `m`) or on Linux (`F7` / `n`).
- **Quick Directory Jump (`F4` / `g`)**: Type or paste any Linux target directory path to jump directly to it or auto-create it.
- **Built-in File Previewer (Text & Hex)**: Press `F3` or `v` to view text files (`.TXT`, `.DOC`, `.BAS`) or inspect binary files (`.PRG`, `.TOS`, `.RSC`, `.PI1`) in a full hex editor view.
- **Atari ST Character Encoding**: Converts Atari GEMDOS extended characters (0x80–0xFF) to standard UTF-8 for Linux compatibility.
- **Multi-File & Batch Operations**: Mark individual files/folders with `Space` in either pane, or extract an entire floppy disk recursively with `F6`.
- **Command Line Mode**: Includes non-interactive listing (`-l`), image creation (`-c` / `--create`), copying into images (`-a` / `--add`), and batch extraction (`-x`).
- **Zero-Setup Launcher**: Bundled `atari-st-extractor` script automatically sets up a virtual environment and runs out-of-the-box on Linux.

---

## 🚀 Quick Start

### 1. Launching Interactive TUI

Run the executable launcher script directly from the project root:

```bash
./atari-st-extractor
```

Or open a specific floppy image directly into the TUI:

```bash
./atari-st-extractor /path/to/disk.st
```

### 2. Command Line Operations

**List contents of a floppy disk image:**
```bash
./atari-st-extractor /path/to/disk.st -l
```

**Extract all files from a floppy disk image to a folder:**
```bash
./atari-st-extractor /path/to/disk.st -x -o /home/user/extracted_disk
```

**Create an empty 720KB Atari ST floppy image (`.st`):**
```bash
./atari-st-extractor /path/to/blank.st --create
```

**Copy files or directories from your computer into a `.st` image:**
```bash
./atari-st-extractor /path/to/blank.st -a game.prg ./docs
```

**Create a 720KB `.st` image and populate a subdirectory in one step:**
```bash
./atari-st-extractor /path/to/disk.st --create -a ./my_games -d /GAMES
```

---

## ⌨️ TUI Keyboard Controls

| Key | Action |
| --- | --- |
| `Tab` | Switch focus between Atari ST Floppy Pane and Linux Host Pane |
| `Up` / `Down` | Move selection cursor in active pane |
| `Enter` | Open directory, load selected floppy image, or preview file |
| `Space` | Toggle multi-selection on file/folder in active pane |
| `F1` or `?` | Open Help modal |
| `F2` or `o` | Open file picker to load a `.st` or `.msa` image |
| `F3` or `v` | Open File Previewer (Text view & Hex mode) |
| `F4` or `g` | Go to / Change Linux Destination Directory Path |
| `F5` or `c` | Copy selected item(s) between panes (ST → Host or Host → ST) |
| `F6` or `a` | Extract ALL contents of the floppy disk recursively |
| `F7` or `n` | Create new folder in current Linux destination directory |
| `F8` or `e` | Create new empty 720KB Atari ST `.st` image in current host directory |
| `F9` or `m` | Create new folder inside the loaded `.st` floppy image |
| `F10` or `q` | Quit application |

---

## 🧪 Running Automated Unit Tests

To run the automated test suite:

```bash
python3 -m unittest discover -s tests
```

---

## 🛠️ Requirements

- **OS**: Linux
- **Python**: Python 3.8 or higher
- **Dependencies**: `textual`, `rich` (automatically installed into local virtualenv by `./atari-st-extractor`)
