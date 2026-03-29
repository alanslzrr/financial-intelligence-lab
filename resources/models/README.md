# pre-trained models

here we document all the pre-trained models we use in the project.
we download them at runtime or save them to `HUGGINGFACE_CACHE_DIR` -- we don't version them in git.

---

## ProsusAI/finbert

- source: https://huggingface.co/ProsusAI/finbert
- what we use it for: sentiment analysis of financial news
- size: ~440 MB
- module: `backend/app/services/sentiment_service.py`
- how to load it:
  ```python
  from transformers import BertTokenizer, BertForSequenceClassification
  tokenizer = BertTokenizer.from_pretrained("ProsusAI/finbert")
  model = BertForSequenceClassification.from_pretrained("ProsusAI/finbert")
  ```
- labels: positive, negative, neutral

---

(we add more models here as we go.)
