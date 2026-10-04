"""Screenshot OCR extraction using Tesseract or EasyOCR."""
from __future__ import annotations

import shutil
from pathlib import Path

LANGUAGE_ALIASES = {
    "en": "eng", "eng": "eng",
    "ar": "ara", "ara": "ara",
    "fr": "fra", "fra": "fra", "french": "fra",
    "de": "deu", "deu": "deu", "german": "deu",
    "es": "spa", "spa": "spa", "spanish": "spa",
    "it": "ita", "ita": "ita",
    "ru": "rus", "rus": "rus",
    "zh": "chi_sim", "ja": "jpn", "ko": "kor",
}


class OCRProcessor:
    def __init__(self, engine: str = "auto", languages: list[str] | None = None):
        self.requested = engine
        self.languages = languages or ["en"]
        self.engine, self.detail = self._resolve_engine()

    def _tesseract_language_string(self) -> str:
        codes = [LANGUAGE_ALIASES.get(lang.lower(), lang.lower()) for lang in self.languages]
        return "+".join(codes)

    def _resolve_engine(self) -> tuple[str, str]:
        if self.requested == "off":
            return "off", "disabled"
        if self.requested in {"tesseract", "auto"}:
            if shutil.which("tesseract"):
                return "tesseract", "Tesseract CLI"
            try:
                import pytesseract
                return "pytesseract", "pytesseract library"
            except ImportError:
                pass
        if self.requested in {"easyocr", "auto"}:
            try:
                import easyocr
                return "easyocr", "EasyOCR library"
            except ImportError:
                pass
        return "off", "No usable OCR engine found"

    def extract(self, path: str | Path) -> dict:
        if self.engine == "off":
            return {"ocr_text": "", "topics": []}
        try:
            text = ""
            if self.engine in {"tesseract", "pytesseract"}:
                import pytesseract
                from PIL import Image
                text = pytesseract.image_to_string(Image.open(path), lang=self._tesseract_language_string())
            elif self.engine == "easyocr":
                import easyocr
                reader = easyocr.Reader(self.languages, gpu=False)
                res = reader.readtext(str(path), detail=0)
                text = " ".join(res)
            cleaned = text.strip()
            topics = []
            lower = cleaned.lower()
            if any(k in lower for k in ["invoice", "receipt", "total", "amount", "paid", "$", "€"]):
                topics.append("receipt")
            if any(k in lower for k in ["def ", "import ", "class ", "function", "const ", "let "]):
                topics.append("code")
            return {"ocr_text": cleaned, "topics": topics}
        except Exception as exc:
            return {"ocr_text": "", "topics": [], "ocr_warning": f"OCR error: {exc}"}
