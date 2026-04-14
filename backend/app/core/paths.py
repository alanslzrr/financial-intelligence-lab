"""
canonical filesystem roots for resources and ml artifacts.

resolution order for each root:
1. explicit env var (`RESOURCES_ROOT`, `ML_MODELS_ROOT`)
2. default computed from this file's location (repo root)

env vars are required inside containers where the repo layout is flattened
(e.g. docker-compose mounts resources at `/app/resources` while the backend
code lives under `/app`). defaults keep local development working without
any extra setup.
"""
from __future__ import annotations

import os
from pathlib import Path


BACKEND_ROOT = Path(__file__).resolve().parents[2]
REPO_ROOT = BACKEND_ROOT.parent


def _resolve_root(env_var: str, default: Path) -> Path:
    override = os.getenv(env_var)
    if override:
        return Path(override).resolve()
    return default


RESOURCES_ROOT = _resolve_root("RESOURCES_ROOT", REPO_ROOT / "resources")
DATASETS_ROOT = RESOURCES_ROOT / "datasets"
ML_MODELS_ROOT = _resolve_root("ML_MODELS_ROOT", REPO_ROOT / "ml_models")
