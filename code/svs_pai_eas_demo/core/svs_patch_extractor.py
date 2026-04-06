from __future__ import annotations

from pathlib import Path
from typing import List, Tuple

from .models import PatchSelection


def limit_patch_candidates(candidates: List[Tuple[int, int]], max_patches: int) -> List[Tuple[int, int]]:
    return candidates[:max_patches]


class SvsPatchExtractor:
    def __init__(self, patch_size: int, thumbnail_size: int, white_threshold: float, white_pixel_threshold: int):
        self.patch_size = patch_size
        self.thumbnail_size = thumbnail_size
        self.white_threshold = white_threshold
        self.white_pixel_threshold = white_pixel_threshold

    def _build_tissue_mask(self, slide):
        import cv2
        import numpy as np

        thumbnail = slide.get_thumbnail((self.thumbnail_size, self.thumbnail_size))
        thumb_np = np.array(thumbnail)
        hsv = cv2.cvtColor(thumb_np, cv2.COLOR_RGB2HSV)
        _, s, _ = cv2.split(hsv)
        _, tissue_mask = cv2.threshold(s, 0, 255, cv2.THRESH_OTSU)
        kernel = np.ones((15, 15), np.uint8)
        tissue_mask = cv2.morphologyEx(tissue_mask, cv2.MORPH_CLOSE, kernel)
        tissue_mask = cv2.morphologyEx(tissue_mask, cv2.MORPH_OPEN, kernel)
        return thumbnail, tissue_mask

    def extract(self, svs_path: str, output_dir: str, max_patches: int) -> List[PatchSelection]:
        import numpy as np
        from openslide import OpenSlide

        output = Path(output_dir)
        output.mkdir(parents=True, exist_ok=True)
        slide = OpenSlide(svs_path)
        try:
            thumbnail, tissue_mask = self._build_tissue_mask(slide)
            width_0, height_0 = slide.level_dimensions[0]
            thumb_w, thumb_h = thumbnail.size
            scale_x = width_0 / thumb_w
            scale_y = height_0 / thumb_h

            candidates = []
            for y in range(0, height_0, self.patch_size):
                for x in range(0, width_0, self.patch_size):
                    mask_x = int(x / scale_x)
                    mask_y = int(y / scale_y)
                    if mask_x >= thumb_w or mask_y >= thumb_h:
                        continue
                    if tissue_mask[mask_y, mask_x] == 0:
                        continue
                    candidates.append((x, y))

            selected = limit_patch_candidates(candidates, max_patches=max_patches)
            patches = []
            for index, (x, y) in enumerate(selected):
                patch = slide.read_region((x, y), 0, (self.patch_size, self.patch_size)).convert("RGB")
                gray = np.array(patch.convert("L"))
                white_ratio = float(np.sum(gray > self.white_pixel_threshold)) / float(gray.size)
                if white_ratio > self.white_threshold:
                    continue
                file_path = output / f"patch_{index}_{x}_{y}.jpg"
                patch.save(file_path, "JPEG", quality=95)
                patches.append(
                    PatchSelection(
                        patch_id=f"patch-{index}",
                        x=x,
                        y=y,
                        level=0,
                        width=self.patch_size,
                        height=self.patch_size,
                        image_path=str(file_path),
                    )
                )
            return patches
        finally:
            slide.close()
