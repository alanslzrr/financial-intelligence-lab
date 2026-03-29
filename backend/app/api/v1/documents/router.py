from fastapi import APIRouter, HTTPException, UploadFile, File

router = APIRouter()


@router.post("/upload")
async def upload_document(file: UploadFile = File(...)):
    """accepts a financial document image and stores it for processing"""
    # TODO: implement via document_service
    raise HTTPException(status_code=501, detail="Not implemented yet")


@router.post("/extract")
async def extract_document(file: UploadFile = File(...)):
    """runs the full ocr + extraction pipeline on a financial document image"""
    # TODO: implement via document_service
    raise HTTPException(status_code=501, detail="Not implemented yet")
