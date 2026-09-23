# Original Project Prompt & Requirements

## User Request

> **Task**: Research, give options, and build an application called **Atari ST Floppy Image Extractor** that takes an Atari ST floppy image file with extension `.st` (or `.msa`). Create a Linux application for console in TUI that can select the image in one window and copy the files to another location (extract files from image to a folder on the Linux machine).

---

## Technical Specifications & Choices

- **Language & Framework**: Python 3 with [Textual](https://textual.textualize.io/) TUI engine.
- **UI Architecture**: Midnight Commander style dual-pane console interface:
  - **Left Pane**: Atari ST Floppy Disk Image navigator (`.st` raw sector & `.msa` Magic Shadow Archiver formats, supporting GEMDOS FAT12 file structures, subdirectories, character encoding conversion).
  - **Right Pane**: Local Linux Host directory navigator (for selecting extraction target folders, navigating parent directories, and creating new folders).
- **Core Keybindings**:
  - `Tab`: Switch pane focus
  - `F1` / `?`: Help modal
  - `F2` / `o`: Open `.st` / `.msa` file selector (with full parent directory navigation)
  - `F3` / `v`: Preview selected file (Text View with GEM char mapping & Hex Dump mode)
  - `F4` / `g`: Go to custom Linux destination path
  - `F5` / `c`: Extract selected file(s)/folder(s)
  - `F6` / `a`: Extract entire floppy disk image recursively
  - `F7` / `n`: Create new folder in current host directory
  - `Space`: Multi-select files/folders
  - `F10` / `q`: Quit
- **Headless / CLI Support**:
  - `-l` / `--list`: Non-interactive file listing
  - `-x` / `--extract` `-o` / `--output`: Headless batch extraction
