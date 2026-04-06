"""legacy document service retained as a placeholder after the OCR pivot."""
from app.schemas.document import ExtractionResponse


class DocumentService:
    async def extract(self, image_bytes: bytes, filename: str) -> ExtractionResponse:
        return ExtractionResponse(
            filename=filename,
            raw_text="",
            operations=[],
            total_extracted=0,
            confidence=None,
        )
