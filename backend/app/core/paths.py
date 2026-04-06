from pathlib import Path


BACKEND_ROOT = Path(__file__).resolve().parents[2]
REPO_ROOT = BACKEND_ROOT.parent
RESOURCES_ROOT = REPO_ROOT / "resources"
DATASETS_ROOT = RESOURCES_ROOT / "datasets"
ML_MODELS_ROOT = REPO_ROOT / "ml_models"

