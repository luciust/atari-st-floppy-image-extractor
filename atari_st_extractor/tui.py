import os
import datetime
from pathlib import Path
from textual.app import App, ComposeResult
from textual.containers import Container, Horizontal, Vertical
from textual.widgets import (
    Header, Footer, DataTable, Static, Button, Label, Input,
    DirectoryTree, TabbedContent, TabPane, OptionList, Markdown
)
from textual.screen import ModalScreen
from textual.binding import Binding
from textual import events

from .st_engine import STFloppyImage, decode_atari_string


class HelpModal(ModalScreen):
    """Modal displaying help and keyboard shortcuts."""

    BINDINGS = [("escape,f1", "dismiss_modal", "Close Help")]

    def compose(self) -> ComposeResult:
        help_md = """
# Atari ST Floppy Image Extractor

### ⌨️ Keyboard Shortcuts & Controls
* **Tab** : Switch focus between Atari ST Floppy pane and Linux Host filesystem pane
* **Up / Down** : Move selection cursor in current table
* **Enter** : Open directory, load `.st`/`.msa` image, or preview file
* **Space** : Select / Unselect entry in active pane for batch copy/extraction
* **F1** or **?** : Open this Help screen
* **F2** or **o** : Open / Load Atari ST `.st` or `.msa` floppy image file (navigate folders & parent `..`)
* **F3** or **v** : Preview selected file in `.st` disk (Text & Hex modes)
* **F4** or **g** : Go to custom Linux Host destination directory path
* **F5** or **c** : Copy selected file(s)/folder(s) between active pane and other pane (ST ↔ Host)
* **F6** or **a** : Extract ALL floppy disk contents recursively to Linux target directory
* **F7** or **n** : Create new folder in Linux Host directory
* **F8** or **e** : Create new empty 720KB Atari ST `.st` floppy image in Host directory
* **F9** or **m** : Create new folder inside loaded `.st` floppy image
* **F10** or **q** : Quit Application

### 💾 Format Details
Supports standard and non-standard Atari ST floppy disk images:
* **.ST** : Raw sector floppy disk images (360K SS, 720K DS, 800K, 880K, 1.44M HD)
* **.MSA** : Magic Shadow Archiver compressed / uncompressed disk images
* **FAT12 / GEMDOS** filesystem with full subdirectory support
        """
        yield Container(
            Static(help_md, id="help_content"),
            Button("Close [Esc]", variant="primary", id="close_help_btn"),
            id="help_dialog"
        )

    def on_button_pressed(self, event: Button.Pressed) -> None:
        if event.button.id == "close_help_btn":
            self.dismiss()

    def action_dismiss_modal(self) -> None:
        self.dismiss()


class PreviewModal(ModalScreen):
    """Modal for viewing file contents in Text or Hex view."""

    BINDINGS = [
        ("escape,f3", "dismiss_modal", "Close Preview"),
        ("t", "toggle_text", "Text View"),
        ("h", "toggle_hex", "Hex View")
    ]

    def __init__(self, filename, text_content, hex_content):
        super().__init__()
        self.filename = filename
        self.text_content = text_content
        self.hex_content = hex_content
        self.mode = "text"

    def compose(self) -> ComposeResult:
        yield Container(
            Static(f"📄 Preview: {self.filename}  [ Press 'T' for Text | 'H' for Hex | Esc to Close ]", id="preview_title"),
            Static(self.text_content, id="preview_body"),
            Horizontal(
                Button("Text Mode [T]", variant="default", id="btn_mode_text"),
                Button("Hex Mode [H]", variant="default", id="btn_mode_hex"),
                Button("Close [Esc]", variant="primary", id="btn_close_preview"),
                id="preview_actions"
            ),
            id="preview_dialog"
        )

    def action_toggle_text(self) -> None:
        self.query_one("#preview_body", Static).update(self.text_content)
        self.mode = "text"

    def action_toggle_hex(self) -> None:
        self.query_one("#preview_body", Static).update(self.hex_content)
        self.mode = "hex"

    def action_dismiss_modal(self) -> None:
        self.dismiss()

    def on_button_pressed(self, event: Button.Pressed) -> None:
        if event.button.id == "btn_mode_text":
            self.action_toggle_text()
        elif event.button.id == "btn_mode_hex":
            self.action_toggle_hex()
        elif event.button.id == "btn_close_preview":
            self.dismiss()


class OpenImageModal(ModalScreen):
    """Modal screen for browsing host filesystem and selecting a .st / .msa image with full parent navigation."""

    BINDINGS = [
        ("escape", "dismiss_modal", "Cancel"),
        ("backspace", "go_up", "Parent Directory"),
        ("u", "go_up", "Parent Directory")
    ]

    def __init__(self, current_dir):
        super().__init__()
        self.picker_dir = os.path.abspath(os.path.expanduser(current_dir or os.getcwd()))

    def compose(self) -> ComposeResult:
        yield Container(
            Static("📂 Select Atari ST Floppy Image File (.st, .msa)", id="open_title"),
            Static(f"Path: {self.picker_dir}", id="open_path_display"),
            Horizontal(
                Button("⬆ Up [Backspace]", variant="default", id="btn_picker_up"),
                Button("🏠 Home [~]", variant="default", id="btn_picker_home"),
                Button("💻 Root [Root]", variant="default", id="btn_picker_root"),
                id="open_nav_bar"
            ),
            DataTable(id="open_file_table"),
            Horizontal(
                Button("Cancel [Esc]", variant="error", id="cancel_open_btn"),
                id="open_actions"
            ),
            id="open_dialog"
        )

    def on_mount(self) -> None:
        table = self.query_one("#open_file_table", DataTable)
        table.add_columns("Name", "Size", "Modified")
        table.cursor_type = "row"
        self.refresh_table()
        table.focus()

    def refresh_table(self) -> None:
        table = self.query_one("#open_file_table", DataTable)
        table.clear()

        try:
            self.picker_dir = os.path.abspath(os.path.expanduser(self.picker_dir))
        except Exception:
            pass

        self.query_one("#open_path_display", Static).update(f"Path: {self.picker_dir}")

        if os.path.dirname(self.picker_dir) != self.picker_dir:
            table.add_row("📁 ..", "<DIR>", "-")

        try:
            items = os.listdir(self.picker_dir)
        except Exception as e:
            self.app.notify(f"Cannot read directory '{self.picker_dir}': {e}", severity="error")
            return

        dirs = []
        st_files = []

        for item in items:
            full_path = os.path.join(self.picker_dir, item)
            try:
                if os.path.isdir(full_path):
                    dirs.append(item)
                elif item.lower().endswith(('.st', '.msa', '.img')):
                    st_files.append(item)
            except Exception:
                pass

        dirs.sort(key=lambda x: x.lower())
        st_files.sort(key=lambda x: x.lower())

        for d in dirs:
            table.add_row(f"📁 {d}", "<DIR>", "-")

        for f in st_files:
            full_path = os.path.join(self.picker_dir, f)
            try:
                sz = f"{os.path.getsize(full_path):,} B"
                mt = datetime.datetime.fromtimestamp(os.path.getmtime(full_path)).strftime("%Y-%m-%d %H:%M")
            except Exception:
                sz = "-"
                mt = "-"
            table.add_row(f"💾 {f}", sz, mt)

    def action_go_up(self) -> None:
        parent = os.path.dirname(self.picker_dir)
        if os.path.exists(parent) and parent != self.picker_dir:
            self.picker_dir = parent
            self.refresh_table()

    def on_data_table_row_selected(self, event: DataTable.RowSelected) -> None:
        table = event.data_table
        try:
            row_cells = table.get_row(event.row_key)
            clean_name = row_cells[0].replace("📁 ", "").replace("💾 ", "")

            if clean_name == "..":
                self.action_go_up()
            else:
                target = os.path.join(self.picker_dir, clean_name)
                if os.path.isdir(target):
                    self.picker_dir = target
                    self.refresh_table()
                elif clean_name.lower().endswith(('.st', '.msa', '.img')):
                    self.dismiss(target)
        except Exception as err:
            self.app.notify(f"Selection error: {err}", severity="error")

    def on_button_pressed(self, event: Button.Pressed) -> None:
        if event.button.id == "cancel_open_btn":
            self.dismiss(None)
        elif event.button.id == "btn_picker_up":
            self.action_go_up()
        elif event.button.id == "btn_picker_home":
            self.picker_dir = os.path.expanduser("~")
            self.refresh_table()
        elif event.button.id == "btn_picker_root":
            self.picker_dir = "/"
            self.refresh_table()

    def action_dismiss_modal(self) -> None:
        self.dismiss(None)


class BaseInputModal(ModalScreen):
    """Reusable single-line text prompt modal."""

    BINDINGS = [("escape", "dismiss_modal", "Cancel")]

    def __init__(self, title_text, default_value="", placeholder="", confirm_label="Confirm [Enter]", dialog_id="create_folder_dialog"):
        super().__init__()
        self.title_text = title_text
        self.default_value = default_value
        self.placeholder = placeholder
        self.confirm_label = confirm_label
        self.dialog_id = dialog_id

    def compose(self) -> ComposeResult:
        yield Container(
            Static(self.title_text, id="prompt_modal_title"),
            Input(value=self.default_value, placeholder=self.placeholder, id="prompt_modal_input"),
            Horizontal(
                Button(self.confirm_label, variant="primary", id="prompt_modal_confirm_btn"),
                Button("Cancel [Esc]", variant="error", id="prompt_modal_cancel_btn"),
                id="prompt_modal_actions"
            ),
            id=self.dialog_id
        )

    def on_mount(self) -> None:
        self.query_one("#prompt_modal_input", Input).focus()

    def on_input_submitted(self, event: Input.Submitted) -> None:
        val = event.value.strip()
        if val:
            self.dismiss(val)

    def on_button_pressed(self, event: Button.Pressed) -> None:
        if event.button.id == "prompt_modal_confirm_btn":
            val = self.query_one("#prompt_modal_input", Input).value.strip()
            self.dismiss(val if val else None)
        elif event.button.id == "prompt_modal_cancel_btn":
            self.dismiss(None)

    def action_dismiss_modal(self) -> None:
        self.dismiss(None)


class GotoHostDirModal(BaseInputModal):
    """Modal dialog for entering a custom host directory path."""

    def __init__(self, current_dir):
        super().__init__(
            title_text="📂 Enter Linux Destination Directory Path:",
            default_value=current_dir,
            placeholder="/path/to/directory",
            confirm_label="Go / Change [Enter]",
            dialog_id="goto_dialog",
        )


class CreateFolderModal(BaseInputModal):
    """Modal dialog for creating a new folder in a directory."""

    def __init__(self, current_dir, target_label="Linux Host"):
        super().__init__(
            title_text=f"📁 Create New Folder in {target_label}: {current_dir}",
            default_value="",
            placeholder="Enter new folder name...",
            confirm_label="Create [Enter]",
            dialog_id="create_folder_dialog",
        )


class CreateEmptyImageModal(BaseInputModal):
    """Modal dialog for creating a new empty 720KB Atari ST (.st) image."""

    def __init__(self, current_dir):
        super().__init__(
            title_text=f"💾 Create Empty 720 KB Atari ST Image (.st) in: {current_dir}",
            default_value="blank_720k.st",
            placeholder="filename.st",
            confirm_label="Create 720KB .ST [Enter]",
            dialog_id="create_folder_dialog",
        )


class AtariSTExtractorApp(App):
    """Main Textual Application for Atari ST Floppy Image Extractor."""

    TITLE = "Atari ST Floppy Image Extractor"
    SUB_TITLE = "Dual-Pane TUI File Extractor & Browser"

    CSS = """
    Screen {
        layout: vertical;
        background: $surface;
    }

    #main_layout {
        height: 1fr;
    }

    .pane_container {
        width: 1fr;
        height: 100%;
        border: solid $accent;
        padding: 0 1;
        margin: 0 1;
    }

    .pane_container:focus-within {
        border: heavy $success;
        background: $boost;
    }

    .pane_header {
        text-style: bold;
        background: $accent-darken-2;
        color: $text;
        padding: 0 1;
    }

    .pane_path {
        background: $panel;
        color: $text-muted;
        padding: 0 1;
    }

    DataTable {
        height: 1fr;
        width: 100%;
    }

    #status_bar {
        height: 1;
        background: $primary-darken-3;
        color: $text-muted;
        padding: 0 1;
    }

    /* Modals */
    #help_dialog {
        padding: 1 2;
        background: $surface;
        border: thick $primary;
        width: 80%;
        height: 80%;
    }

    #open_dialog {
        padding: 1 2;
        background: $surface;
        border: thick $primary;
        width: 85%;
        height: 85%;
    }

    #open_title {
        text-style: bold;
        background: $primary-darken-2;
        padding: 0 1;
        margin-bottom: 1;
    }

    #open_path_display {
        background: $panel;
        color: $text-muted;
        padding: 0 1;
        margin-bottom: 1;
    }

    #open_nav_bar {
        height: 3;
        margin-bottom: 1;
    }

    #open_nav_bar Button {
        margin-right: 1;
    }

    #open_file_table {
        height: 1fr;
        border: solid $secondary;
    }

    #goto_dialog, #create_folder_dialog {
        padding: 1 2;
        background: $surface;
        border: thick $accent;
        width: 70%;
        height: auto;
    }

    #create_folder_dialog {
        border: thick $success;
    }

    #prompt_modal_title {
        text-style: bold;
        margin-bottom: 1;
    }

    #prompt_modal_input {
        margin-bottom: 1;
    }

    #prompt_modal_actions {
        height: 3;
        align: right middle;
    }

    #preview_dialog {
        padding: 1 2;
        background: $surface;
        border: thick $success;
        width: 90%;
        height: 90%;
    }

    #preview_title {
        text-style: bold;
        background: $success-darken-2;
        padding: 0 1;
        margin-bottom: 1;
    }

    #preview_body {
        height: 1fr;
        border: solid $secondary;
        overflow-y: scroll;
        padding: 1;
    }

    #preview_actions, #open_actions {
        height: 3;
        align: right middle;
        margin-top: 1;
    }
    """

    BINDINGS = [
        Binding("tab", "switch_pane", "Switch Pane", show=True),
        Binding("f1", "show_help", "Help", show=True),
        Binding("question_mark", "show_help", "Help", show=False),
        Binding("f2", "open_image", "Open ST Image", show=True),
        Binding("o", "open_image", "Open ST Image", show=False),
        Binding("f3", "preview_file", "Preview File", show=True),
        Binding("v", "preview_file", "Preview File", show=False),
        Binding("f4", "goto_host_dir", "Go to Host Dir", show=True),
        Binding("g", "goto_host_dir", "Go to Host Dir", show=False),
        Binding("f5", "copy_selected", "Copy/Extract", show=True),
        Binding("c", "copy_selected", "Copy/Extract", show=False),
        Binding("f6", "extract_all", "Extract All", show=True),
        Binding("a", "extract_all", "Extract All", show=False),
        Binding("f7", "create_folder", "New Folder", show=True),
        Binding("n", "create_folder", "New Folder", show=False),
        Binding("f8", "create_empty_image", "New 720K .ST", show=True),
        Binding("e", "create_empty_image", "New 720K .ST", show=False),
        Binding("f9", "create_st_folder", "New ST Dir", show=True),
        Binding("m", "create_st_folder", "New ST Dir", show=False),
        Binding("space", "toggle_selection", "Select/Unselect", show=True),
        Binding("f10", "quit", "Quit", show=True),
        Binding("q", "quit", "Quit", show=False),
    ]

    def __init__(self, initial_image_path=None, initial_host_dir=None):
        super().__init__()
        self.st_image = None
        self.initial_image_path = initial_image_path
        self.host_dir = os.path.abspath(os.path.expanduser(initial_host_dir or os.getcwd()))
        self.st_current_cluster = 0 # 0 means root
        self.st_path_stack = [] # [(name, cluster)]
        self.st_selected_items = set() # Set of filenames in current ST view
        self.host_selected_items = set() # Set of filenames in current Host view

    def compose(self) -> ComposeResult:
        yield Header(show_clock=True)
        yield Horizontal(
            # Left Pane: Atari ST Image Contents
            Vertical(
                Static("💾 Atari ST Floppy Image: (No Image Loaded)", id="st_pane_header", classes="pane_header"),
                Static("Path: A:\\", id="st_pane_path", classes="pane_path"),
                DataTable(id="st_table"),
                classes="pane_container",
                id="st_pane"
            ),
            # Right Pane: Host File System
            Vertical(
                Static(f"🐧 Linux Host Directory: {os.path.basename(self.host_dir) or '/'}", id="host_pane_header", classes="pane_header"),
                Static(f"Path: {self.host_dir}", id="host_pane_path", classes="pane_path"),
                DataTable(id="host_table"),
                classes="pane_container",
                id="host_pane"
            ),
            id="main_layout"
        )
        yield Static("Ready. Press F2 to open a .st/.msa image, or F8 to create an empty 720KB .st image.", id="status_bar")
        yield Footer()

    def on_mount(self) -> None:
        # Setup Atari ST Table
        st_table = self.query_one("#st_table", DataTable)
        st_table.add_columns("Sel", "Name", "Size", "Attr", "Cluster", "Date/Time")
        st_table.cursor_type = "row"

        # Setup Host Table
        host_table = self.query_one("#host_table", DataTable)
        host_table.add_columns("Sel", "Name", "Size", "Type", "Modified")
        host_table.cursor_type = "row"

        self.refresh_host_table()

        if self.initial_image_path and os.path.exists(self.initial_image_path):
            self.load_st_image(self.initial_image_path)

        st_table.focus()

    def set_status(self, message: str) -> None:
        self.query_one("#status_bar", Static).update(message)

    def load_st_image(self, filepath: str) -> None:
        try:
            self.st_image = STFloppyImage(filepath)
            self.st_current_cluster = 0
            self.st_path_stack = []
            self.st_selected_items.clear()

            header_text = f"💾 ST Image: {self.st_image.filename} [{self.st_image.format_type}] — {self.st_image.get_geometry_desc()}"
            self.query_one("#st_pane_header", Static).update(header_text)

            self.refresh_st_table()
            self.set_status(f"Loaded image '{self.st_image.filename}'. {self.st_image.get_geometry_desc()}")
            self.notify(f"Successfully loaded '{self.st_image.filename}'", severity="information")
        except Exception as e:
            self.notify(f"Failed to open image: {e}", severity="error")
            self.set_status(f"Error loading image: {e}")

    def refresh_st_table(self) -> None:
        st_table = self.query_one("#st_table", DataTable)
        st_table.clear()

        path_str = "A:\\" + "\\".join(p[0] for p in self.st_path_stack)
        if self.st_image:
            free_kb = self.st_image.get_free_bytes() // 1024
            total_kb = self.st_image.get_total_data_bytes() // 1024
            self.query_one("#st_pane_path", Static).update(f"Path: {path_str}  |  Free: {free_kb} KB / {total_kb} KB")
        else:
            self.query_one("#st_pane_path", Static).update(f"Path: {path_str}")
            return

        try:
            entries = self.st_image.list_root() if self.st_current_cluster == 0 else self.st_image.list_subdir(self.st_current_cluster)
        except Exception as e:
            self.set_status(f"Error reading floppy directory: {e}")
            entries = []

        if self.st_current_cluster != 0:
            st_table.add_row("[ ]", "📁 ..", "<DIR>", "DIR", "-", "-")

        for e in entries:
            if e["name"] in (".", ".."):
                continue
            is_sel = "[*]" if e["name"] in self.st_selected_items else "[ ]"
            name_display = f"📁 {e['name']}" if e["is_dir"] else f"📄 {e['name']}"
            size_display = "<DIR>" if e["is_dir"] else f"{e['size']:,} B"
            st_table.add_row(
                is_sel,
                name_display,
                size_display,
                e["attr_str"],
                str(e["cluster"]),
                e["datetime"]
            )

    def refresh_host_table(self) -> None:
        host_table = self.query_one("#host_table", DataTable)
        host_table.clear()

        try:
            self.host_dir = os.path.abspath(os.path.expanduser(self.host_dir))
        except Exception:
            pass

        self.query_one("#host_pane_header", Static).update(f"🐧 Host Directory: {os.path.basename(self.host_dir) or '/'}")
        self.query_one("#host_pane_path", Static).update(f"Path: {self.host_dir}")

        if os.path.dirname(self.host_dir) != self.host_dir:
            host_table.add_row("[ ]", "📁 ..", "<DIR>", "Folder", "-")

        try:
            items = os.listdir(self.host_dir)
        except Exception as e:
            self.set_status(f"Cannot read host directory '{self.host_dir}': {e}")
            self.notify(f"Cannot read directory: {self.host_dir}", severity="error")
            return

        def safe_sort_key(item_name):
            full = os.path.join(self.host_dir, item_name)
            try:
                is_d = os.path.isdir(full)
            except Exception:
                is_d = False
            return (not is_d, item_name.lower())

        try:
            items.sort(key=safe_sort_key)
        except Exception:
            items.sort(key=lambda x: x.lower())

        for item in items:
            full_path = os.path.join(self.host_dir, item)
            
            try:
                is_dir = os.path.isdir(full_path)
            except Exception:
                is_dir = False

            try:
                if is_dir:
                    size_str = "<DIR>"
                    type_str = "Folder"
                else:
                    sz = os.path.getsize(full_path)
                    size_str = f"{sz:,} B"
                    type_str = "File"
            except Exception:
                size_str = "<UNREADABLE>"
                type_str = "Unknown"

            try:
                mtime_ts = os.path.getmtime(full_path)
                mtime = datetime.datetime.fromtimestamp(mtime_ts).strftime("%Y-%m-%d %H:%M")
            except Exception:
                mtime = "-"

            is_sel = "[*]" if item in self.host_selected_items else "[ ]"
            name_display = f"📁 {item}" if is_dir else f"📄 {item}"
            host_table.add_row(is_sel, name_display, size_str, type_str, mtime)

    # Event Handlers & Actions
    def action_switch_pane(self) -> None:
        st_table = self.query_one("#st_table", DataTable)
        host_table = self.query_one("#host_table", DataTable)

        if st_table.has_focus:
            host_table.focus()
            self.set_status("Active Pane: Linux Host Filesystem")
        else:
            st_table.focus()
            self.set_status("Active Pane: Atari ST Floppy Image")

    def action_show_help(self) -> None:
        self.push_screen(HelpModal())

    def action_open_image(self) -> None:
        def handle_open(path):
            if path:
                self.load_st_image(path)
        self.push_screen(OpenImageModal(self.host_dir), handle_open)

    def action_goto_host_dir(self) -> None:
        def handle_goto(target_path):
            if target_path:
                expanded = os.path.abspath(os.path.expanduser(target_path))
                if not os.path.exists(expanded):
                    try:
                        os.makedirs(expanded, exist_ok=True)
                        self.notify(f"Created directory '{expanded}'", severity="information")
                    except Exception as e:
                        self.notify(f"Could not create directory '{expanded}': {e}", severity="error")
                        return
                self.host_dir = expanded
                self.host_selected_items.clear()
                self.refresh_host_table()
                self.query_one("#host_table", DataTable).focus()
                self.set_status(f"Host directory set to: {self.host_dir}")

        self.push_screen(GotoHostDirModal(self.host_dir), handle_goto)

    def action_create_folder(self) -> None:
        def handle_create(folder_name):
            if folder_name:
                new_path = os.path.join(self.host_dir, folder_name)
                try:
                    os.makedirs(new_path, exist_ok=True)
                    self.refresh_host_table()
                    self.query_one("#host_table", DataTable).focus()
                    self.notify(f"Created folder '{folder_name}' in '{self.host_dir}'", severity="information")
                    self.set_status(f"Created new folder '{folder_name}'")
                except Exception as e:
                    self.notify(f"Failed to create folder '{folder_name}': {e}", severity="error")

        self.push_screen(CreateFolderModal(self.host_dir), handle_create)

    def action_create_empty_image(self) -> None:
        def handle_create_image(filename):
            if not filename:
                return
            clean_name = os.path.basename(filename.strip())
            if not clean_name:
                self.notify("Invalid image filename.", severity="error")
                return
            if not clean_name.lower().endswith(".st"):
                clean_name += ".st"
            target_path = os.path.join(self.host_dir, clean_name)
            if os.path.exists(target_path):
                self.notify(f"File '{clean_name}' already exists in '{self.host_dir}'.", severity="error")
                return
            try:
                STFloppyImage.create_empty_720kb(target_path)
                self.refresh_host_table()
                self.load_st_image(target_path)
                self.set_status(f"Created and loaded empty 720KB .st image: {target_path}")
            except Exception as e:
                self.notify(f"Failed to create .st image: {e}", severity="error")

        self.push_screen(CreateEmptyImageModal(self.host_dir), handle_create_image)

    def action_create_st_folder(self) -> None:
        if not self.st_image:
            self.notify("No floppy image loaded. Press F2 to open or F8 to create one.", severity="warning")
            return
        if self.st_image.format_type != "ST":
            self.notify("Cannot modify .MSA images directly. Create or open a .ST image.", severity="warning")
            return

        path_str = "A:\\" + "\\".join(p[0] for p in self.st_path_stack)

        def handle_create_st_dir(folder_name):
            if not folder_name:
                return
            backup = bytearray(self.st_image.data)
            try:
                entry = self.st_image.create_directory(folder_name, parent_cluster=self.st_current_cluster)
                self.st_image.save()
                self.refresh_st_table()
                self.refresh_host_table()
                self.notify(f"Created ST folder '{entry['name']}'", severity="information")
                self.set_status(f"Created ST folder '{entry['name']}' in {path_str}")
            except Exception as e:
                self.st_image.data = backup
                self.notify(f"Failed to create ST folder: {e}", severity="error")

        self.push_screen(CreateFolderModal(path_str, target_label="Atari ST Image"), handle_create_st_dir)

    def action_toggle_selection(self) -> None:
        st_table = self.query_one("#st_table", DataTable)
        host_table = self.query_one("#host_table", DataTable)

        if st_table.has_focus and self.st_image:
            table = st_table
            selected_set = self.st_selected_items
            refresh_fn = self.refresh_st_table
        elif host_table.has_focus:
            table = host_table
            selected_set = self.host_selected_items
            refresh_fn = self.refresh_host_table
        else:
            return

        row_idx = table.cursor_row
        if row_idx is None or row_idx < 0:
            return

        try:
            row_data = table.get_row_at(row_idx)
            raw_name = row_data[1]
            clean_name = raw_name.replace("📁 ", "").replace("📄 ", "")

            if clean_name == "..":
                return

            if clean_name in selected_set:
                selected_set.remove(clean_name)
            else:
                selected_set.add(clean_name)

            refresh_fn()
            table.move_cursor(row=row_idx)
        except Exception:
            pass

    def action_preview_file(self) -> None:
        if not self.st_image:
            self.notify("No floppy image loaded. Press F2 to open one.", severity="warning")
            return

        st_table = self.query_one("#st_table", DataTable)
        if not st_table.has_focus:
            st_table.focus()

        row_idx = st_table.cursor_row
        if row_idx is None:
            return

        try:
            row_data = st_table.get_row_at(row_idx)
            clean_name = row_data[1].replace("📁 ", "").replace("📄 ", "")

            if clean_name == "..":
                return

            entries = self.st_image.list_root() if self.st_current_cluster == 0 else self.st_image.list_subdir(self.st_current_cluster)
            target_entry = next((e for e in entries if e["name"] == clean_name), None)

            if not target_entry or target_entry["is_dir"]:
                self.notify(f"'{clean_name}' is a directory. Select a file to preview.", severity="warning")
                return

            text_preview = self.st_image.generate_text_preview(target_entry["cluster"], target_entry["size"])
            hex_preview = self.st_image.generate_hex_preview(target_entry["cluster"], target_entry["size"])

            self.push_screen(PreviewModal(clean_name, text_preview, hex_preview))
        except Exception as e:
            self.notify(f"Cannot preview file: {e}", severity="error")

    def action_copy_selected(self) -> None:
        host_table = self.query_one("#host_table", DataTable)
        if host_table.has_focus:
            self._copy_selected_from_host()
        else:
            self.action_extract_selected()

    def _copy_selected_from_host(self) -> None:
        if not self.st_image:
            self.notify("No Atari ST image loaded. Press F2 to open or F8 to create a 720KB .st image.", severity="warning")
            return
        if self.st_image.format_type != "ST":
            self.notify("Cannot copy files into .MSA images directly. Open or create a .ST image.", severity="warning")
            return

        host_table = self.query_one("#host_table", DataTable)
        target_names = []
        if self.host_selected_items:
            target_names = sorted(self.host_selected_items, key=lambda s: s.lower())
        else:
            row_idx = host_table.cursor_row
            if row_idx is not None:
                try:
                    row_data = host_table.get_row_at(row_idx)
                    clean_name = row_data[1].replace("📁 ", "").replace("📄 ", "")
                    if clean_name != "..":
                        target_names = [clean_name]
                except Exception:
                    pass

        if not target_names:
            self.notify("No host files or folders selected to copy into image.", severity="warning")
            return

        backup = bytearray(self.st_image.data)
        try:
            count = 0
            for name in target_names:
                src_path = os.path.join(self.host_dir, name)
                count += self.st_image.copy_host_path_recursive(
                    src_path, dir_cluster=self.st_current_cluster, overwrite=True
                )
            self.st_image.save()
        except Exception as e:
            self.st_image.data = backup
            self.notify(f"Failed to copy to ST image: {e}", severity="error")
            self.set_status(f"Copy error: {e}")
            return

        self.host_selected_items.clear()
        self.refresh_host_table()
        self.refresh_st_table()
        free_kb = self.st_image.get_free_bytes() // 1024
        self.notify(f"Copied {count} file(s) into '{self.st_image.filename}' ({free_kb} KB free)", severity="information")
        self.set_status(f"Copied {count} file(s) to {self.st_image.filename} ({free_kb} KB free)")

    def action_extract_selected(self) -> None:
        if not self.st_image:
            self.notify("No floppy image loaded.", severity="warning")
            return

        entries = self.st_image.list_root() if self.st_current_cluster == 0 else self.st_image.list_subdir(self.st_current_cluster)

        targets = []
        if self.st_selected_items:
            targets = [e for e in entries if e["name"] in self.st_selected_items]
        else:
            st_table = self.query_one("#st_table", DataTable)
            row_idx = st_table.cursor_row
            if row_idx is not None:
                try:
                    row_data = st_table.get_row_at(row_idx)
                    clean_name = row_data[1].replace("📁 ", "").replace("📄 ", "")
                    if clean_name != "..":
                        t = next((e for e in entries if e["name"] == clean_name), None)
                        if t:
                            targets = [t]
                except Exception:
                    pass

        if not targets:
            self.notify("No files or folders selected for extraction.", severity="warning")
            return

        count = 0
        for t in targets:
            dest_path = os.path.join(self.host_dir, t["name"])
            if t["is_dir"]:
                count += self.st_image.extract_directory_recursive(t["cluster"], dest_path)
            else:
                self.st_image.extract_file(t["cluster"], t["size"], dest_path)
                count += 1

        self.st_selected_items.clear()
        self.refresh_st_table()
        self.refresh_host_table()
        self.notify(f"Extracted {count} item(s) to '{self.host_dir}'", severity="information")
        self.set_status(f"Extracted {count} item(s) to {self.host_dir}")

    def action_extract_all(self) -> None:
        if not self.st_image:
            self.notify("No floppy image loaded.", severity="warning")
            return

        target_dir = os.path.join(self.host_dir, os.path.splitext(self.st_image.filename)[0])
        count = self.st_image.extract_directory_recursive(0, target_dir)

        self.refresh_host_table()
        self.notify(f"Extracted ALL {count} file(s) to folder '{os.path.basename(target_dir)}'", severity="information")
        self.set_status(f"Full image extracted ({count} files) to {target_dir}")

    def on_data_table_row_selected(self, event: DataTable.RowSelected) -> None:
        table = event.data_table

        if table.id == "st_table" and self.st_image:
            try:
                row_cells = table.get_row(event.row_key)
                clean_name = row_cells[1].replace("📁 ", "").replace("📄 ", "")

                if clean_name == "..":
                    if self.st_path_stack:
                        self.st_path_stack.pop()
                        self.st_current_cluster = self.st_path_stack[-1][1] if self.st_path_stack else 0
                        self.st_selected_items.clear()
                        self.refresh_st_table()
                else:
                    entries = self.st_image.list_root() if self.st_current_cluster == 0 else self.st_image.list_subdir(self.st_current_cluster)
                    e = next((x for x in entries if x["name"] == clean_name), None)
                    if e and e["is_dir"]:
                        self.st_path_stack.append((e["name"], e["cluster"]))
                        self.st_current_cluster = e["cluster"]
                        self.st_selected_items.clear()
                        self.refresh_st_table()
                    elif e and not e["is_dir"]:
                        self.action_preview_file()
            except Exception as err:
                self.set_status(f"Error handling ST table selection: {err}")

        elif table.id == "host_table":
            try:
                row_cells = table.get_row(event.row_key)
                clean_name = row_cells[1].replace("📁 ", "").replace("📄 ", "")

                if clean_name == "..":
                    parent = os.path.dirname(self.host_dir)
                    if os.path.exists(parent) and parent != self.host_dir:
                        self.host_dir = parent
                        self.host_selected_items.clear()
                        self.refresh_host_table()
                else:
                    target = os.path.join(self.host_dir, clean_name)
                    if os.path.isdir(target):
                        self.host_dir = target
                        self.host_selected_items.clear()
                        self.refresh_host_table()
                    elif clean_name.lower().endswith(('.st', '.msa', '.img')):
                        self.load_st_image(target)
            except Exception as err:
                self.set_status(f"Error navigating host directory: {err}")


def launch_tui(image_path=None, host_dir=None):
    """Launch the Textual TUI Application."""
    app = AtariSTExtractorApp(initial_image_path=image_path, initial_host_dir=host_dir)
    app.run()
