import os
from dataclasses import dataclass
from typing import Callable, Dict, List, Optional, Tuple

from docx import Document
from openpyxl import load_workbook
from pptx import Presentation

from translator_core import LLMTranslator

ProgressCallback = Callable[[float, str], None]


@dataclass
class FileDetails:
    name: str
    extension: str
    size_bytes: int
    slides: Optional[int] = None
    sheets: Optional[int] = None
    rows: Optional[int] = None
    columns: Optional[int] = None


def _safe_progress(callback: Optional[ProgressCallback], value: float, message: str) -> None:
    if callback:
        callback(max(0.0, min(1.0, value)), message)


def _docx_text_units(document: Document) -> List[Tuple[str, object]]:
    units: List[Tuple[str, object]] = []

    for paragraph in document.paragraphs:
        for run in paragraph.runs:
            if run.text and run.text.strip():
                units.append((run.text, run))

    for table in document.tables:
        for row in table.rows:
            for cell in row.cells:
                for paragraph in cell.paragraphs:
                    for run in paragraph.runs:
                        if run.text and run.text.strip():
                            units.append((run.text, run))

    return units


def _pptx_text_units(presentation: Presentation) -> List[Tuple[str, object]]:
    units: List[Tuple[str, object]] = []

    for slide in presentation.slides:
        for shape in slide.shapes:
            if not getattr(shape, "has_text_frame", False):
                continue
            if not shape.text_frame:
                continue
            for paragraph in shape.text_frame.paragraphs:
                for run in paragraph.runs:
                    if run.text and run.text.strip():
                        units.append((run.text, run))

    return units


def _xlsx_text_units(workbook) -> List[Tuple[str, object]]:
    units: List[Tuple[str, object]] = []

    for ws in workbook.worksheets:
        for row in ws.iter_rows():
            for cell in row:
                if isinstance(cell.value, str) and cell.value.strip():
                    units.append((cell.value, cell))

    return units


def detect_document_language(file_path: str, translator: LLMTranslator, max_chars: int = 2000) -> str:
    ext = os.path.splitext(file_path)[1].lower()
    chunks: List[str] = []

    if ext == ".docx":
        doc = Document(file_path)
        for text, _ in _docx_text_units(doc):
            chunks.append(text)
            if sum(len(c) for c in chunks) >= max_chars:
                break

    elif ext == ".pptx":
        pres = Presentation(file_path)
        for text, _ in _pptx_text_units(pres):
            chunks.append(text)
            if sum(len(c) for c in chunks) >= max_chars:
                break

    elif ext == ".xlsx":
        wb = load_workbook(file_path)
        for text, _ in _xlsx_text_units(wb):
            chunks.append(text)
            if sum(len(c) for c in chunks) >= max_chars:
                break

    sample = "\n".join(chunks)[:max_chars]
    return translator.detect_language(sample)


def get_file_details(file_path: str) -> FileDetails:
    name = os.path.basename(file_path)
    ext = os.path.splitext(file_path)[1].lower()
    size_bytes = os.path.getsize(file_path)

    details = FileDetails(name=name, extension=ext, size_bytes=size_bytes)

    if ext == ".pptx":
        pres = Presentation(file_path)
        details.slides = len(pres.slides)

    elif ext == ".xlsx":
        wb = load_workbook(file_path, read_only=True)
        details.sheets = len(wb.worksheets)
        max_rows = 0
        max_cols = 0
        for ws in wb.worksheets:
            max_rows = max(max_rows, ws.max_row or 0)
            max_cols = max(max_cols, ws.max_column or 0)
        details.rows = max_rows
        details.columns = max_cols

    return details


def translate_docx(file_path: str, output_path: str, translator: LLMTranslator, target_language_code: str, progress_callback: Optional[ProgressCallback] = None) -> Dict[str, str]:
    doc = Document(file_path)
    units = _docx_text_units(doc)
    total = len(units) or 1

    source_code = "unknown"

    for index, (original_text, run) in enumerate(units, start=1):
        result = translator.translate_text(original_text, target_language_code)
        run.text = result.translated_text
        source_code = result.source_language_code

        pct = index / total
        _safe_progress(progress_callback, pct, f"Translating Word text blocks: {index}/{total}")

    doc.save(output_path)
    return {
        "source_language_code": source_code,
        "target_language_code": target_language_code,
        "output_path": output_path,
    }


def translate_pptx(file_path: str, output_path: str, translator: LLMTranslator, target_language_code: str, progress_callback: Optional[ProgressCallback] = None) -> Dict[str, str]:
    pres = Presentation(file_path)
    units = _pptx_text_units(pres)
    total = len(units) or 1

    source_code = "unknown"

    for index, (original_text, run) in enumerate(units, start=1):
        result = translator.translate_text(original_text, target_language_code)
        run.text = result.translated_text
        source_code = result.source_language_code

        pct = index / total
        _safe_progress(progress_callback, pct, f"Translating slide text blocks: {index}/{total}")

    pres.save(output_path)
    return {
        "source_language_code": source_code,
        "target_language_code": target_language_code,
        "output_path": output_path,
    }


def translate_xlsx(file_path: str, output_path: str, translator: LLMTranslator, target_language_code: str, progress_callback: Optional[ProgressCallback] = None) -> Dict[str, str]:
    wb = load_workbook(file_path)
    units = _xlsx_text_units(wb)
    total = len(units) or 1

    source_code = "unknown"

    for index, (original_text, cell) in enumerate(units, start=1):
        result = translator.translate_text(original_text, target_language_code)
        cell.value = result.translated_text
        source_code = result.source_language_code

        pct = index / total
        _safe_progress(progress_callback, pct, f"Translating spreadsheet cells: {index}/{total}")

    wb.save(output_path)
    return {
        "source_language_code": source_code,
        "target_language_code": target_language_code,
        "output_path": output_path,
    }


def translate_document(file_path: str, output_path: str, translator: LLMTranslator, target_language_code: str, progress_callback: Optional[ProgressCallback] = None) -> Dict[str, str]:
    ext = os.path.splitext(file_path)[1].lower()

    if ext == ".docx":
        return translate_docx(file_path, output_path, translator, target_language_code, progress_callback)
    if ext == ".pptx":
        return translate_pptx(file_path, output_path, translator, target_language_code, progress_callback)
    if ext == ".xlsx":
        return translate_xlsx(file_path, output_path, translator, target_language_code, progress_callback)

    raise ValueError(f"Unsupported file type: {ext}. Supported formats are .docx, .xlsx, .pptx")
