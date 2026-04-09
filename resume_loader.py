"""
Resume Loader — extracts text from uploaded .docx files.
Works on in-memory bytes so no files need to be written to disk.
"""

import io
from docx import Document


def extract_text(file_bytes: bytes) -> str:
    """Extract plain text from a .docx file given as raw bytes."""
    doc = Document(io.BytesIO(file_bytes))
    return "\n".join(p.text for p in doc.paragraphs if p.text.strip())


def load_resumes(files: list[tuple[str, bytes]]) -> dict[str, str]:
    """
    Given a list of (filename, file_bytes) tuples, return {filename: text}.
    Skips files that cannot be parsed and prints a warning.
    """
    resumes = {}
    for name, data in files:
        try:
            resumes[name] = extract_text(data)
        except Exception as e:
            print(f"Warning: could not parse {name}: {e}")
    return resumes
