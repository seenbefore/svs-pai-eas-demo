from pathlib import Path

from .models import PatchResult, PipelineSummary
from .result_renderer import draw_boxes


def summarize_results(svs_path: str, results: list[PatchResult]) -> PipelineSummary:
    sperm_count = 0
    spermatocyte_count = 0
    failed_count = 0

    for result in results:
        if result.error:
            failed_count += 1
        for box in result.boxes:
            if box.label == "Sperm":
                sperm_count += 1
            elif box.label == "Spermatocyte":
                spermatocyte_count += 1

    return PipelineSummary(
        svs_path=svs_path,
        patch_count=len(results),
        success_count=len(results) - failed_count,
        failed_count=failed_count,
        sperm_count=sperm_count,
        spermatocyte_count=spermatocyte_count,
    )


class DemoPipeline:
    def __init__(self, extractor, client, render_dir: str):
        self.extractor = extractor
        self.client = client
        self.render_dir = Path(render_dir)

    def run(self, svs_path: str, patch_dir: str, max_patches: int) -> tuple[list[PatchResult], PipelineSummary]:
        patches = self.extractor.extract(svs_path=svs_path, output_dir=patch_dir, max_patches=max_patches)
        results: list[PatchResult] = []
        self.render_dir.mkdir(parents=True, exist_ok=True)

        for patch in patches:
            try:
                boxes = self.client.infer_image(patch.image_path)
                rendered_path = str(self.render_dir / f"{patch.patch_id}.jpg")
                draw_boxes(patch.image_path, rendered_path, boxes)
                results.append(PatchResult(patch=patch, boxes=boxes, rendered_path=rendered_path, error=None))
            except Exception as exc:
                results.append(PatchResult(patch=patch, boxes=[], rendered_path=None, error=str(exc)))

        summary = summarize_results(svs_path, results)
        return results, summary
