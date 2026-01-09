import os
import re
from PIL import Image

# ------------------------------------------------------------
# CONFIGURATION
# ------------------------------------------------------------

# Valid image types
VALID_EXTENSIONS = {'.jpg', '.jpeg', '.png'}

# Matches chapter folder names like:
#   Blame039-EN
#   Blame039-EN-A
#   Blame039-EN-B
CHAPTER_FOLDER_REGEX = re.compile(r'^blame(\d{3})-en(?:-([a-z]))?$')

# Patterns to extract page numbers (first match wins)
PAGE_PATTERNS = [
    re.compile(r'page[\-_]?(\d{1,3})'),     # page001 or page_001
    re.compile(r'(\d{1,3})-(\d{1,3})'),     # 010-011 double page
    re.compile(r'v\d+_page(\d{1,3})'),      # v1_page001
    re.compile(r'(\d{1,3})')                # last fallback: any number
]

# Substrings that indicate "cover" files to exclude
COVER_KEYWORDS = ['cover']


# ------------------------------------------------------------
# HELPER FUNCTIONS
# ------------------------------------------------------------

def parse_chapter_folder(folder_name):
    """
    Normalize folder names like 'Blame039-EN-A' and extract:
      chapter_num = int(39)
      part_suffix = 'a' or '' if no suffix
    Returns (chapter_num, part_suffix) or (None, None) if not matching.
    """
    name = folder_name.lower()
    match = CHAPTER_FOLDER_REGEX.match(name)
    if not match:
        return None, None
    chapter_num = int(match.group(1))
    part_suffix = match.group(2) or ''  # '' sorts before 'a','b',...
    return chapter_num, part_suffix


def extract_page_number(filename):
    """
    Given a filename like 'BlameV1_page010-011.jpg', return a numeric page index.
    Strategy:
      1) lowercase filename
      2) try multiple regex patterns
      3) return first numeric hit as integer
    If no numeric info found, return None.
    """
    fname = filename.lower()
    for pattern in PAGE_PATTERNS:
        m = pattern.search(fname)
        if m:
            # If pattern has two groups (double-page), take the first
            if len(m.groups()) >= 2 and m.group(1).isdigit():
                return int(m.group(1))
            # Single capturing group or fallback
            if m.group(1).isdigit():
                return int(m.group(1))
    return None


def is_image_file(filename):
    """
    Check if filename ends with a valid image extension.
    Returns True for .jpg/.jpeg/.png, False otherwise.
    """
    _, ext = os.path.splitext(filename.lower())
    return ext in VALID_EXTENSIONS


def is_cover_file(filename):
    """
    Return True if filename contains any known cover-related keyword.
    Example matches:
      frontcover, backcover, cover, etc.
    """
    fname = filename.lower()
    return any(keyword in fname for keyword in COVER_KEYWORDS)


# ------------------------------------------------------------
# MAIN LOGIC
# ------------------------------------------------------------

def main():
    print("SCRIPT STARTED")

    # Root folder = location where script is executed
    root_dir = os.getcwd()

    # PDF output directory
    pdf_output_dir = os.path.join(root_dir, 'pdfs')
    if not os.path.isdir(pdf_output_dir):
        os.makedirs(pdf_output_dir)

    # Detect chapter folders
    chapters = {}  # chapter_num -> list of (part_suffix, folder_path)
    for entry in os.listdir(root_dir):
        full_path = os.path.join(root_dir, entry)
        if os.path.isdir(full_path):
            chapter_num, part_suffix = parse_chapter_folder(entry)
            if chapter_num is not None:
                chapters.setdefault(chapter_num, []).append((part_suffix, full_path))

    if not chapters:
        print("No chapter folders found. Check naming format: BlameNNN-EN")
        return

    # Sort chapters by numeric chapter number
    sorted_chapters = sorted(chapters.items(), key=lambda x: x[0])

    # Process each chapter
    for chapter_num, parts in sorted_chapters:
        print(f"Processing chapter {chapter_num:03d} ...")

        # Sort parts by suffix ('', 'a', 'b', ...)
        parts.sort(key=lambda x: x[0])

        page_entries = []  # store (page_num_or_None, filename, full_path)

        for part_suffix, folder_path in parts:
            for filename in os.listdir(folder_path):
                if not is_image_file(filename):
                    continue
                if is_cover_file(filename):
                    # Exclude cover files entirely
                    continue

                full_path = os.path.join(folder_path, filename)
                page_num = extract_page_number(filename)
                page_entries.append((page_num, filename.lower(), full_path))

        if not page_entries:
            print(f"  Warning: No valid image pages found for chapter {chapter_num:03d}. Skipping.")
            continue

        # Sorting logic:
        # If any page numbers exist → sort by (page_num is None? after : before)
        # If all page_num are None → fallback alphabetical filename sorting
        any_numbers = any(p[0] is not None for p in page_entries)

        if any_numbers:
            # Sort numerically first; None goes last; then by filename
            page_entries.sort(key=lambda x: (x[0] is None, x[0] if x[0] is not None else 99999, x[1]))
        else:
            # Alphabetical fallback sort
            page_entries.sort(key=lambda x: x[1])

        # Load and convert images
        pil_images = []
        for page_num, filename, full_path in page_entries:
            img = Image.open(full_path)
            if img.mode in ("RGBA", "P"):
                img = img.convert("RGB")
            pil_images.append(img)

        # Create output PDF name
        output_pdf_name = f"Blame!_C{chapter_num:03d}.pdf"
        output_pdf_path = os.path.join(pdf_output_dir, output_pdf_name)

        # Save PDF
        first, rest = pil_images[0], pil_images[1:]
        first.save(output_pdf_path, "PDF", resolution=100.0, save_all=True, append_images=rest)

        print(f"  Created: {output_pdf_path}")

    print("All chapters processed.")

if __name__ == "__main__":
    main()
