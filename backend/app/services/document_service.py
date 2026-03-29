"""we receive an image, preprocess it, run ocr, extract data and return it"""
from app.vision.preprocessor import Preprocessor
from app.vision.ocr_engine import OCREngine
from app.vision.extractor import Extractor
from app.schemas.document import ExtractionResponse


class DocumentService:
    def __init__(self):
        self.preprocessor = Preprocessor()
        self.ocr = OCREngine()
        self.extractor = Extractor()

    async def extract(self, image_bytes: bytes, filename: str) -> ExtractionResponse:
        """runs the full pipeline on a document image"""
        # TODO: preprocessor -> OCR -> extractor -> return structured data
        raise NotImplementedError("DocumentService not yet implemented")
