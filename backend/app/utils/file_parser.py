from pathlib import Path

from fastapi import HTTPException, status


def parse_text_file(file_path: Path) -> str:
    for encoding in ("utf-8", "utf-8-sig", "gb18030"):
        try:
            return file_path.read_text(encoding=encoding)
        except UnicodeDecodeError:
            continue
    raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Unsupported text encoding")


def parse_pdf_file(file_path: Path) -> str:
    try:
        from pypdf import PdfReader
    except ImportError as exc:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="pypdf is not installed") from exc

    reader = PdfReader(str(file_path))
    texts: list[str] = []
    for page in reader.pages:
        text = page.extract_text() or ""
        if text.strip():
            texts.append(text)
    return "\n\n".join(texts)


def parse_document(file_path: str) -> str:
    path = Path(file_path)
    suffix = path.suffix.lower()
    if suffix in {".txt", ".md", ".markdown"}:
        return parse_text_file(path)
    if suffix == ".pdf":
        return parse_pdf_file(path)
    raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Only txt, md and pdf files are supported")

