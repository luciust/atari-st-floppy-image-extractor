# 🏭 Production Deployment & Operations Guide (PROD.md)

This document details production deployment, system-wide installation, standalone binary distribution, automation workflows, and operational maintenance for **Atari ST Floppy Image Extractor**.

---

## 📌 Release Status & Specs

- **Version**: `1.0.0`
- **Target OS**: Linux (x86_64, ARM64, ARMv7)
- **Runtime Environment**: Python >= 3.8
- **Core Dependencies**: `textual`, `rich`
- **Data Integrity Guarantee**: Existing floppy `.st` and `.msa` files are opened in binary read mode when browsing/extracting; `.st` writes use atomic in-memory snapshots before persisting on explicit create/copy operations.

---

## ⚙️ Installation & Packaging Options

### Option 1: Standalone Portable Launcher (Default)

The repository includes a zero-dependency launcher wrapper script [`atari-st-extractor`](file:///home/lucius/retro/atari.st/AGY/atari-st-floppy-image-manager/atari-st-extractor) that automatically provisions an isolated Python virtual environment on first run.

To install globally for all users on a Linux host:

```bash
sudo ln -sf "$(pwd)/atari-st-extractor" /usr/local/bin/atari-st-extractor
```

Now any user can run `atari-st-extractor` from any directory terminal.

---

### Option 2: System-wide Package Installation (`pip` / `pipx`)

You can build and install the package using Python standard packaging tools:

**Using `pipx` (Recommended for isolated CLI tools):**
```bash
pipx install .
```

**Using `pip`:**
```bash
pip install .
```

After installation, the binary `atari-st-extractor` will be available in standard `$PATH` (`/usr/local/bin` or `~/.local/bin`).

---

### Option 3: Compiling Standalone Binary Executable (PyInstaller)

To bundle the application into a single standalone Linux binary executable (no Python installation required on target machine):

1. Install PyInstaller:
   ```bash
   ./.venv/bin/pip install pyinstaller
   ```
2. Compile standalone binary:
   ```bash
   ./.venv/bin/pyinstaller --onefile --name atari-st-extractor atari_st_extractor/cli.py
   ```
3. The compiled static binary will be generated at `dist/atari-st-extractor`.

---

## 🤖 Automated & Headless Archival Workflows

The application supports non-interactive execution for server pipelines, batch processing, or CI/CD retro-computing conversion scripts.

### Batch Extract Floppy Image to Target Directory:
```bash
atari-st-extractor /path/to/floppy.st -x -o /var/archive/extracted_floppies/disk1
```

### Inspect Disk Image Contents Non-interactively:
```bash
atari-st-extractor /path/to/floppy.msa -l
```

### Batch Script Example (Extract all `.st` images in a folder):
```bash
for img in /path/to/floppies/*.st; do
    name=$(basename "$img" .st)
    atari-st-extractor "$img" -x -o "/path/to/extracted/$name"
done
```

---

## 🧪 Production Verification & Quality Assurance

Prior to deploying or releasing a new build, execute the automated unit test suite:

```bash
python3 -m unittest discover -s tests
```

Expected output:
```
.......
----------------------------------------------------------------------
Ran 7 tests in 0.004s

OK
```

---

## 🔒 Security & Reliability Controls

1. **Floppy Image Safety**: Floppy files are parsed using strict read-only binary streams (`open(filepath, "rb")`).
2. **Resilient Host Stat Handling**: Broken symlinks, sockets, devices, or permission-restricted files in host directories do not crash or abort directory rendering.
3. **Circular FAT Chain Protection**: FAT12 cluster chain traversal includes circular reference detection to prevent infinite loops on corrupted retro disk images.
