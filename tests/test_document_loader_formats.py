from csv import writer
from pathlib import Path

from backend.rag.ingestion.document_loader import DocumentLoader


def test_csv_and_text_formats_are_extracted_with_workspace_metadata(tmp_path):
    csv_path = tmp_path / "metrics.csv"
    with csv_path.open("w", encoding="utf-8", newline="") as handle:
        output = writer(handle)
        output.writerow(["metric", "value"])
        output.writerow(["MRR", "0.82"])

    txt_path = tmp_path / "notes.txt"
    txt_path.write_text("Research notes for the workspace.", encoding="utf-8")
    md_path = tmp_path / "guide.md"
    md_path.write_text("# Guide\nWorkspace specific content.", encoding="utf-8")

    loader = DocumentLoader()
    for path, expected in ((csv_path, "MRR"), (txt_path, "Research notes"), (md_path, "Guide")):
        documents = loader.load(
            str(path), document_id="doc-123", user_id="user-123", workspace_id="ws-123"
        )
        assert documents
        assert expected in documents[0].content
        assert documents[0].metadata["workspace_id"] == "ws-123"
        assert documents[0].metadata["document_id"] == "doc-123"


def test_loader_rejects_unsupported_extension(tmp_path):
    path = tmp_path / "payload.exe"
    path.write_bytes(b"not supported")
    try:
        DocumentLoader().load(str(path))
    except ValueError as exc:
        assert "Unsupported file format" in str(exc)
    else:
        raise AssertionError("Unsupported files must be rejected.")
