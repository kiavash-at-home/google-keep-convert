#!/usr/bin/env python3
# ==============================================================================
# keep2nc.py - Google Keep to Markdown/Notes Converter
#
# Copyright (C) 2026
#
# This program is free software: you can redistribute it and/or modify
# it under the terms of the GNU General Public License as published by
# the Free Software Foundation, either version 3 of the License, or
# (at your option) any later version.
#
# This program is distributed in the hope that it will be useful,
# but WITHOUT ANY WARRANTY; without even the implied warranty of
# MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE. See the
# GNU General Public License for more details.
#
# You should have received a copy of the GNU General Public License
# along with this program. If not, see <https://www.gnu.org/licenses/>.
# ==============================================================================

import re
import shutil
import subprocess
import sys
from pathlib import Path

# ------------------------------------------------------------
# Helpers
# ------------------------------------------------------------

def run(cmd):
    try:
        subprocess.run(cmd, check=True, capture_output=True, text=True)
    except subprocess.CalledProcessError as e:
        print(f"Error running command: {' '.join(cmd)}", file=sys.stderr)
        print(f"Stderr: {e.stderr}", file=sys.stderr)
        raise

def fix_html_image_paths(html_path, input_dir, fixed_path):
    # Google Keep native exports break pathing for local images.
    # This pre-forces them to absolute paths so Pandoc can find them during parse.
    text = Path(html_path).read_text(encoding="utf-8")
    fixed = re.sub(r'src="', f'src="{input_dir}/', text)
    Path(fixed_path).write_text(fixed, encoding="utf-8")

def html_to_docx(fixed_html, input_dir, docx_path):
    run([
        "pandoc",
        str(fixed_html),
        "--resource-path", str(input_dir),
        "-f", "html",
        "-t", "docx",
        "--embed-resources",
        "--standalone",
        "-o", str(docx_path)
    ])

def docx_to_markdown_and_extract(docx_path, media_dir, md_path):
    run([
        "pandoc",
        str(docx_path),
        "-f", "docx",
        "-t", "gfm",
        "--extract-media", str(media_dir),
        "-o", str(md_path)
    ])

def move_and_remap_images(media_dir, output_dir, note_name, md_path):
    media_sub = Path(media_dir) / "media"
    if not media_sub.exists():
        return 0

    md_text = md_path.read_text(encoding="utf-8")

    # Clean up filename characters to prevent OS path issues
    safe_name = re.sub(r'[^A-Za-z0-9._-]', '_', note_name)
    counter = 1
    moved_count = 0

    for img in sorted(media_sub.iterdir()):
        if img.is_file():
            ext = img.suffix.lower()
            new_name = f"{safe_name}_img{counter:03d}{ext}"
            counter += 1
            moved_count += 1

            target = output_dir / new_name
            shutil.copy(img, target)

            escaped = re.escape(img.name)

            # Fix standard markdown image links.
            # Handles path variations (media/img, ./media/img, media\img)
            md_text = re.sub(
                rf'!\[(.*?)\]\(\s*(?:\./)?media[/\\]{escaped}\s*\)',
                f'![\\1]({new_name})',
                md_text
            )

            # Convert fallback raw HTML <img> tags to clean Markdown syntax instead of losing them
            md_text = re.sub(
                rf'<img[^>]+src=["\'](?:\./)?media[/\\]{escaped}["\'][^>]*>',
                f'![]({new_name})',
                md_text
            )

    # Nuclear sweep for any dead or broken structural HTML image fragments left over
    md_text = re.sub(r'<img[^>]+>', '', md_text)

    # General file formatting cleanup
    md_text = md_text.replace("\r\n", "\n")
    md_text = re.sub(r'[ \t]+$', '', md_text, flags=re.MULTILINE)

    md_path.write_text(md_text, encoding="utf-8")
    return moved_count

def cleanup_markdown(md_path):
    if not md_path.exists():
        return

    text = md_path.read_text(encoding="utf-8")

    # Get rid of annoying Pandoc structural div wrappers
    text = re.sub(r'^:::\s*.*$', '', text, flags=re.MULTILINE)
    text = re.sub(r'{\.[^}]*}', '', text)

    # Nuke the Google Keep timestamp block at the top without touching actual note text dates
    text = re.sub(r'^[A-Z][a-z]{2} \d{1,2}, \d{4}.*\n', '', text)

    # Translate Keep's weird checkbox symbols into native GitHub Flavored Markdown checkboxes
    text = re.sub(r'^\s*[-*]?\s*☑\s*', '- [x] ', text, flags=re.MULTILINE)
    text = re.sub(r'^\s*[-*]?\s*☐\s*', '- [ ] ', text, flags=re.MULTILINE)

    # Keep layout spacing tightly bound (max 2 consecutive newlines)
    text = re.sub(r'\n{3,}', '\n\n', text)

    # Remove Windows line breaks and trailing whitespaces
    text = text.replace("\r\n", "\n")
    text = re.sub(r'[ \t]+$', '', text, flags=re.MULTILINE)

    md_path.write_text(text, encoding="utf-8")

# ------------------------------------------------------------
# Main conversion
# ------------------------------------------------------------

def convert_keep(input_dir, output_dir):
    input_dir = Path(input_dir)
    output_dir = Path(output_dir)

    output_dir.mkdir(parents=True, exist_ok=True)

    total_notes = 0
    total_images = 0
    deleted_empty = 0

    # Sorted glob iteration ensures consistent execution ordering across runs
    for html_file in sorted(input_dir.glob("*.html")):
        total_notes += 1
        note_name = html_file.stem
        print(f"→ Converting {note_name}")

        fixed_html = output_dir / f"{note_name}.fixed.html"
        docx_path = output_dir / f"{note_name}.docx"
        md_path = output_dir / f"{note_name}.md"
        media_dir = output_dir / f"{note_name}-media"

        # NOTE: We loop through a intermediate DOCX step intentionally.
        # Direct HTML -> Markdown readers in Pandoc completely drop heavy inline nested lists
        # and attributes. Routing through a layout-heavy docx reader preserves note formatting perfectly.
        fix_html_image_paths(html_file, input_dir, fixed_html)
        html_to_docx(fixed_html, input_dir, docx_path)
        docx_to_markdown_and_extract(docx_path, media_dir, md_path)

        total_images += move_and_remap_images(media_dir, output_dir, note_name, md_path)

        cleanup_markdown(md_path)

        # Drop the file entirely if formatting/stripping left it totally blank
        if md_path.exists() and md_path.stat().st_size == 0:
            md_path.unlink()
            deleted_empty += 1

        # Trash temporary pipeline files cleanly to avoid massive directory spam
        fixed_html.unlink(missing_ok=True)
        docx_path.unlink(missing_ok=True)
        shutil.rmtree(media_dir, ignore_errors=True)

    print("\nDone!")
    print(f"Converted notes: {total_notes}")
    print(f"Extracted images: {total_images}")
    print(f"Deleted empty notes: {deleted_empty}")
    print(f"Output saved to: {output_dir}")

# ------------------------------------------------------------
# Entry point
# ------------------------------------------------------------

if __name__ == "__main__":
    if len(sys.argv) != 3:
        print("Usage: keep2nc.py <Keep folder> <Notes folder>")
        sys.exit(1)

    # Sanity check for system environment dependencies
    if not shutil.which("pandoc"):
        print("ERROR: Pandoc is not installed or not available in PATH.", file=sys.stderr)
        sys.exit(1)

    convert_keep(sys.argv[1], sys.argv[2])
