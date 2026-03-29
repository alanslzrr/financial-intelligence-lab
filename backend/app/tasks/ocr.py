from app.core.celery_app import celery_app


@celery_app.task(name="app.tasks.ocr.extract_document", bind=True)
def extract_document(self, document_id: str, file_path: str):
    """
    async task: extract data from a financial document using ocr.
    we run this on the 'ml' queue.

    args:
        document_id: uuid of the document
        file_path: path to the file on disk

    returns:
        dict with extracted data
    """
    # TODO: implement when the ocr module is ready
    return {
        "document_id": document_id,
        "file_path": file_path,
        "status": "stub_completed",
    }
