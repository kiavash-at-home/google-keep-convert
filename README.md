# Google Keep to Markdown Converter (`keep2nc`)

A high‑fidelity Python tool that batch‑converts Google Keep Takeout HTML files into clean, portable Markdown notes with properly extracted and locally re‑linked media.

## Why this script exists

Google Keep exports notes as HTML, but Pandoc’s HTML reader struggles with them. Direct conversion (`-f html -t gfm`) often results in:

- flattened or broken nested lists

- missing inline formatting

- malformed checkboxes

- inconsistent spacing

- unreliable image handling

`keep2nc` solves this by using a **two‑stage conversion pipeline** that preserves Keep’s formatting far more accurately:

1. **HTML to DOCX** 
   Pandoc’s DOCX writer captures Keep’s structure, inline styles, and embedded images with high fidelity.

2. **DOCX to Markdown** 
   Pandoc’s DOCX reader is significantly more reliable than its HTML reader, producing clean, predictable Markdown output.

The result is Markdown that closely matches the original Keep note.

## Features

- Uses an intermediate DOCX step to preserve nested lists, bold/italic text, spacing, and inline structures.

- Extracts embedded images, renames them using safe deterministic filenames, places them next to their corresponding `.md` file, and updates all Markdown and HTML image references.

- Converts Keep’s checkbox symbols (`☑` / `☐`) into standard Markdown (`- [x]` / `- [ ]`), removes Keep timestamps and layout metadata, normalizes line endings, and trims trailing whitespace.

- Automatically deletes intermediate `.fixed.html`, `.docx`, and temporary media folders. Removes Markdown files that become empty after cleanup.

- Prints a clear summary of:
  
  - notes converted
  
  - images extracted
  
  - empty notes removed

## Prerequisites

- **Python 3.8+**

- **Pandoc**

## Usage

1. Export your Google Keep data via [Google Takeout](https://takeout.google.com/) (choose **HTML** format).

2. Extract the ZIP file.

3. Run the converter:

bash

```
python3 keep2nc.py /path/to/Keep/Takeout/Folder /path/to/Output/Notes
```

### Example output structure

Code

```
/path/to/Output/Notes/
  ├── Travel_Checklist.md
  ├── Travel_Checklist_img001.jpg
  ├── Travel_Checklist_img002.png
  └── Project_Ideas.md
```

## License

This project is licensed under the **GNU General Public License v3.0 (GPLv3)**.
See the header inside `keep2nc.py` or the included `LICENSE` file for full terms.
