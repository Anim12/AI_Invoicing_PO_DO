from pathlib import Path


class PDFService:
    def __init__(self, output_dir: str = "storage/pdfs"):
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)

    def create_preview(self, document_id: int) -> str:
        path = self.output_dir / f"document-{document_id}.txt"
        path.write_text(f"PDF preview placeholder for document {document_id}", encoding="utf-8")
        return str(path)
