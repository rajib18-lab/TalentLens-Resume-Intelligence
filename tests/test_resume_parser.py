import unittest

import pymupdf as fitz

from resume_parser import MAX_RESUME_CHARS, ResumeParseError, extract_resume_text


def make_pdf(text: str) -> bytes:
    document = fitz.open()
    remaining = text
    while remaining:
        page = document.new_page()
        page_text = remaining[:5_000]
        lines = "\n".join(
            page_text[index : index + 80]
            for index in range(0, len(page_text), 80)
        )
        page.insert_textbox(fitz.Rect(30, 30, 580, 760), lines, fontsize=6)
        remaining = remaining[len(page_text) :]
    content = document.tobytes()
    document.close()
    return content


class ResumeParserTests(unittest.TestCase):
    def test_extracts_pdf_text(self) -> None:
        result = extract_resume_text(make_pdf("Python engineer with data experience"))

        self.assertIn("Python engineer", result.text)
        self.assertFalse(result.truncated)

    def test_rejects_pdf_without_extractable_text(self) -> None:
        document = fitz.open()
        document.new_page()
        content = document.tobytes()
        document.close()

        with self.assertRaisesRegex(ResumeParseError, "no selectable text"):
            extract_resume_text(content)

    def test_rejects_empty_file(self) -> None:
        with self.assertRaisesRegex(ResumeParseError, "empty"):
            extract_resume_text(b"")

    def test_limits_long_extracted_text(self) -> None:
        result = extract_resume_text(make_pdf("x" * (MAX_RESUME_CHARS + 100)))

        self.assertLessEqual(len(result.text), MAX_RESUME_CHARS)
        self.assertTrue(result.truncated)


if __name__ == "__main__":
    unittest.main()
