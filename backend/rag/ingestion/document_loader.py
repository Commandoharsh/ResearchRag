"""Extract text from supported office, tabular, markdown and PDF files."""
from pathlib import Path
import csv

from backend.rag.ingestion.document import Document


SUPPORTED_EXTENSIONS = {".pdf", ".docx", ".txt", ".md", ".csv", ".xlsx", ".pptx"}


class DocumentLoader:
    def load(self, file_path: str, document_id=None, user_id=None, workspace_id=None):
        path = Path(file_path)
        if not path.is_file():
            raise FileNotFoundError(f"File not found: {file_path}")
        ext = path.suffix.lower()
        if ext not in SUPPORTED_EXTENSIONS:
            raise ValueError(f"Unsupported file format: {ext or 'unknown'}")
        if ext == ".pdf":
            from pypdf import PdfReader
            reader = PdfReader(str(path))
            parts = [(page.extract_text() or "", {"page": str(i + 1)}) for i, page in enumerate(reader.pages)]
        elif ext == ".docx":
            from docx import Document as WordDocument
            doc = WordDocument(str(path))
            parts = [(p.text, {"section": "paragraph"}) for p in doc.paragraphs if p.text.strip()]
            for ti, table in enumerate(doc.tables, 1):
                rows = [" | ".join(cell.text.strip() for cell in row.cells) for row in table.rows]
                parts.append(("\n".join(rows), {"table": str(ti)}))
        elif ext in {".txt", ".md"}:
            parts = [(path.read_text(encoding="utf-8-sig", errors="replace"), {"page": "1"})]
        elif ext == ".csv":
            with path.open("r", encoding="utf-8-sig", newline="") as handle:
                parts = [("\n".join(" | ".join(row) for row in csv.reader(handle)), {"table": "csv"})]
        elif ext == ".xlsx":
            from openpyxl import load_workbook
            workbook = load_workbook(path, read_only=True, data_only=True)
            parts = []
            for sheet in workbook.worksheets:
                rows = [" | ".join("" if value is None else str(value) for value in row) for row in sheet.iter_rows(values_only=True)]
                parts.append(("\n".join(rows), {"sheet": sheet.title}))
            workbook.close()
        else:
            from pptx import Presentation
            presentation = Presentation(str(path))
            parts = []
            for index, slide in enumerate(presentation.slides, 1):
                texts = [shape.text for shape in slide.shapes if getattr(shape, "has_text_frame", False) and shape.text.strip()]
                parts.append(("\n".join(texts), {"page": str(index), "slide": str(index)}))
        metadata = {"source": path.name, "file_type": ext.lstrip(".")}
        if document_id:
            metadata["document_id"] = document_id
        if user_id:
            metadata["user_id"] = user_id
        if workspace_id:
            metadata["workspace_id"] = workspace_id
        documents = []
        for text, location in parts:
            if text and text.strip():
                documents.append(Document(content=text.strip(), metadata={**metadata, **location}))
        return documents
