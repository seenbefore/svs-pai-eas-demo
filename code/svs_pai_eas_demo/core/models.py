from dataclasses import dataclass, field
from typing import List, Optional


@dataclass
class PatchSelection:
    patch_id: str
    x: int
    y: int
    level: int
    width: int
    height: int
    image_path: str


@dataclass
class BoundingBox:
    label: str
    confidence: float
    x1: float
    y1: float
    x2: float
    y2: float


@dataclass
class PatchResult:
    patch: PatchSelection
    boxes: List[BoundingBox] = field(default_factory=list)
    rendered_path: Optional[str] = None
    error: Optional[str] = None

    @property
    def total_boxes(self) -> int:
        return len(self.boxes)


@dataclass
class PipelineSummary:
    svs_path: str
    patch_count: int
    success_count: int
    failed_count: int
    sperm_count: int
    spermatocyte_count: int
