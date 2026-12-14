from __future__ import annotations

import io
from contextlib import nullcontext
from typing import Any

import open_clip
import torch
from PIL import Image, UnidentifiedImageError, ImageOps


class FashionClipModel:
    def __init__(self, model_name: str, device: str = "auto") -> None:
        self.model_name = model_name
        self.device = self._resolve_device(device)
        self._device_type = "cuda" if self.device.type == "cuda" else "cpu"
        self._model_reference = (
            model_name if model_name.startswith("hf-hub:") else f"hf-hub:{model_name}"
        )

        self.model, _, self.preprocess = open_clip.create_model_and_transforms(
            self._model_reference,
            device=self.device,
        )
        self.tokenizer = open_clip.get_tokenizer(self._model_reference)
        self.model.eval()

    def extract(
        self,
        *,
        model_text: str,
        structured_metadata: dict[str, Any],
        image_bytes: bytes | None,
    ) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "model_name": self.model_name,
            "device": str(self.device),
            "structured_metadata": structured_metadata,
            "model_text": model_text,
            "embeddings": {},
            "image_metadata": {"status": "missing"},
        }

        with torch.inference_mode():
            autocast_ctx = (
                torch.amp.autocast(device_type=self._device_type)
                if self._device_type == "cuda"
                else nullcontext()
            )
            with autocast_ctx:
                payload["embeddings"]["text"] = self._text_embedding(model_text)

                if image_bytes:
                    image_embedding, image_meta = self._image_embedding(image_bytes)
                    payload["image_metadata"] = image_meta
                    if image_embedding is not None:
                        payload["embeddings"]["image"] = image_embedding

        return payload

    def embed_text(self, model_text: str) -> list[float]:
        with torch.inference_mode():
            autocast_ctx = (
                torch.amp.autocast(device_type=self._device_type)
                if self._device_type == "cuda"
                else nullcontext()
            )
            with autocast_ctx:
                return self._text_embedding(model_text)

    def _text_embedding(self, text_value: str) -> list[float]:
        tokens = self.tokenizer([text_value]).to(self.device)
        embedding = self.model.encode_text(tokens)
        return self._normalize_embedding(embedding[0])

    def _image_embedding(self, image_bytes: bytes) -> tuple[list[float] | None, dict[str, Any]]:
        try:
            image = ImageOps.exif_transpose(Image.open(io.BytesIO(image_bytes)))
            image_format = image.format or "Unknown"
            rgb_image = image.convert("RGB")
        except (UnidentifiedImageError, OSError):
            return None, {"status": "decode_failed"}

        image_tensor = self.preprocess(rgb_image).unsqueeze(0).to(self.device)
        embedding = self.model.encode_image(image_tensor)

        return self._normalize_embedding(embedding[0]), {
            "status": "available",
            "format": image_format,
            "size_bytes": len(image_bytes),
        }

    @staticmethod
    def _normalize_embedding(tensor: torch.Tensor) -> list[float]:
        denominator = tensor.norm(p=2)
        if float(denominator) > 0:
            tensor = tensor / denominator
        return tensor.detach().float().cpu().tolist()

    @staticmethod
    def _resolve_device(configured_device: str) -> torch.device:
        if configured_device == "cpu":
            return torch.device("cpu")
        if configured_device == "cuda":
            return torch.device("cuda")
        return torch.device("cuda" if torch.cuda.is_available() else "cpu")
