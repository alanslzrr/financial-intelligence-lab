from __future__ import annotations

import logging

import numpy as np
import torch
from PIL import Image
from torchvision import models, transforms


logger = logging.getLogger(__name__)


class ViTEmbedder:
    def __init__(self) -> None:
        self._model = None
        self._transform = transforms.Compose(
            [
                transforms.Resize((224, 224)),
                transforms.ToTensor(),
                transforms.Normalize(
                    mean=[0.485, 0.456, 0.406],
                    std=[0.229, 0.224, 0.225],
                ),
            ]
        )

    def _load_model(self) -> None:
        if self._model is not None:
            return

        try:
            weights = models.ViT_B_16_Weights.DEFAULT
            vit = models.vit_b_16(weights=weights)
            logger.info("loaded pretrained vit_b_16 weights")
        except Exception as exc:
            logger.warning("failed to load pretrained ViT weights, using uninitialized model: %s", exc)
            vit = models.vit_b_16(weights=None)

        vit.heads = torch.nn.Identity()
        vit.eval()
        self._model = vit

    def embed(self, scalogram_img: np.ndarray) -> np.ndarray:
        self._load_model()

        if scalogram_img.dtype != np.uint8:
            image = np.clip(scalogram_img, 0, 255).astype(np.uint8)
        else:
            image = scalogram_img

        pil_image = Image.fromarray(image)
        tensor = self._transform(pil_image).unsqueeze(0)

        with torch.no_grad():
            embedding = self._model(tensor).squeeze(0).cpu().numpy().astype(np.float32)

        return embedding
