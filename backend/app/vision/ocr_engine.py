"""
ocr engine wrapper - gap 4 (computer vision).

we support tesseract (default) and easyocr as backends.
"""
import os


class OCREngine:
    """
    thin wrapper around tesseract or easyocr.

    we configure it via env vars:
    - OCR_ENGINE: "tesseract" (default) | "easyocr"
    - TESSERACT_PATH: path to tesseract binary (default: /usr/bin/tesseract)
    """

    def __init__(self):
        self.engine = os.getenv("OCR_ENGINE", "tesseract")
        self.tesseract_path = os.getenv("TESSERACT_PATH", "/usr/bin/tesseract")

    def extract_text(self, preprocessed_image) -> str:
        """
        runs ocr on a preprocessed image and returns the raw extracted text.

        args:
            preprocessed_image: numpy array (uint8, grayscale) from preprocessor

        returns:
            raw ocr text string
        """
        if self.engine == "tesseract":
            return self._run_tesseract(preprocessed_image)
        elif self.engine == "easyocr":
            return self._run_easyocr(preprocessed_image)
        else:
            raise ValueError(f"Unknown OCR engine: {self.engine}")

    def _run_tesseract(self, image) -> str:
        import pytesseract
        pytesseract.pytesseract.tesseract_cmd = self.tesseract_path
        return pytesseract.image_to_string(image, lang="spa+eng")

    def _run_easyocr(self, image) -> str:
        import easyocr
        reader = easyocr.Reader(["es", "en"], gpu=False)
        results = reader.readtext(image, detail=0)
        return "\n".join(results)
