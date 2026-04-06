from pathlib import Path

from PIL import Image, ImageDraw

from .models import BoundingBox, PipelineSummary


def draw_boxes(input_path: str, output_path: str, boxes: list[BoundingBox]) -> str:
    """Render boxes onto a patch image and save a JPEG copy."""
    image = Image.open(input_path).convert("RGB")
    draw = ImageDraw.Draw(image)
    for box in boxes:
        draw.rectangle((box.x1, box.y1, box.x2, box.y2), outline="red", width=3)
        draw.text((box.x1, box.y1), f"{box.label} {box.confidence:.2f}", fill="red")
    Path(output_path).parent.mkdir(parents=True, exist_ok=True)
    image.save(output_path, "JPEG", quality=95)
    return output_path


def build_summary_text(summary: PipelineSummary) -> str:
    return (
        f"SVS: {summary.svs_path}\n"
        f"共处理 {summary.patch_count} 张 patch，成功 {summary.success_count} 张，失败 {summary.failed_count} 张。\n"
        f"精子 {summary.sperm_count} 个，精母细胞 {summary.spermatocyte_count} 个。"
    )
