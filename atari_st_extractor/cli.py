import sys
import os
import argparse
from .st_engine import STFloppyImage
from .tui import launch_tui


def main():
    parser = argparse.ArgumentParser(
        description="Atari ST Floppy Image Extractor (.st, .msa)",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""Examples:
  atari-st-extractor                      # Launch interactive TUI
  atari-st-extractor game.st               # Open game.st directly in TUI
  atari-st-extractor game.st -l            # List files in game.st
  atari-st-extractor game.st -x -o ./out   # Extract all files in game.st to ./out directory
"""
    )
    parser.add_argument("image", nargs="?", help="Path to Atari ST floppy image file (.st or .msa)")
    parser.add_argument("-x", "--extract", action="store_true", help="Extract all files from image non-interactively")
    parser.add_argument("-o", "--output", help="Destination folder for extraction (default: current directory or image folder name)")
    parser.add_argument("-l", "--list", action="store_true", help="List floppy disk image contents non-interactively")
    parser.add_argument("--tui", action="store_true", help="Force interactive TUI mode (default if no batch flags)")

    args = parser.parse_args()

    if args.image and not os.path.exists(args.image):
        print(f"Error: Specified image file '{args.image}' does not exist.", file=sys.stderr)
        sys.exit(1)

    # List mode
    if args.list:
        if not args.image:
            print("Error: Image path required for --list option.", file=sys.stderr)
            sys.exit(1)
        img = STFloppyImage(args.image)
        print(f"Image: {img.filename} [{img.format_type}] — {img.get_geometry_desc()}")
        print("-" * 60)
        
        def print_dir(cluster, prefix=""):
            entries = img.list_root() if cluster == 0 else img.list_subdir(cluster)
            for e in entries:
                if e["name"] in (".", ".."):
                    continue
                type_tag = "[DIR] " if e["is_dir"] else "      "
                size_tag = f"{e['size']:>8,d} B" if not e["is_dir"] else "<DIR>".rjust(10)
                print(f"{prefix}{type_tag} {e['name']:<16} {size_tag}   {e['datetime']}  {e['attr_str']}")
                if e["is_dir"]:
                    print_dir(e["cluster"], prefix + "  ")

        print_dir(0)
        sys.exit(0)

    # Batch Extraction Mode
    if args.extract:
        if not args.image:
            print("Error: Image path required for --extract option.", file=sys.stderr)
            sys.exit(1)
            
        img = STFloppyImage(args.image)
        out_dir = args.output
        if not out_dir:
            base_name = os.path.splitext(os.path.basename(args.image))[0]
            out_dir = os.path.join(os.getcwd(), base_name)
            
        print(f"Extracting '{img.filename}' ({img.get_geometry_desc()}) to '{out_dir}'...")
        count = img.extract_directory_recursive(0, out_dir)
        print(f"Successfully extracted {count} file(s) to '{out_dir}'.")
        sys.exit(0)

    # Interactive TUI mode (default)
    launch_tui(image_path=args.image, host_dir=args.output)


if __name__ == "__main__":
    main()
