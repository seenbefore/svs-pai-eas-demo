from pathlib import Path

from PIL import Image

from code.svs_pai_eas_demo.app import build_result_option_labels, get_displayable_results
from code.svs_pai_eas_demo.core.models import (
    BoundingBox,
    PatchResult,
    PatchSelection,
    PipelineSummary,
)
from code.svs_pai_eas_demo.core.pipeline import DemoPipeline, summarize_results
from code.svs_pai_eas_demo.core.result_renderer import build_summary_text, draw_boxes


def test_config_example_exists():
    config_path = Path(__file__).resolve().parents[1] / "config.example.json"
    assert config_path.exists()


def test_app_entry_exists():
    app_path = Path(__file__).resolve().parents[1] / "app.py"
    assert app_path.exists()


def test_patch_result_total_boxes():
    result = PatchResult(
        patch=PatchSelection(
            patch_id="patch-1",
            x=10,
            y=20,
            level=0,
            width=512,
            height=512,
            image_path="patch_1.jpg",
        ),
        boxes=[
            BoundingBox(label="Sperm", confidence=0.91, x1=1, y1=2, x2=11, y2=12),
            BoundingBox(label="Spermatocyte", confidence=0.82, x1=21, y1=22, x2=31, y2=32),
        ],
        rendered_path="rendered_patch_1.jpg",
        error=None,
    )
    assert result.total_boxes == 2


def test_get_displayable_results_filters_missing_and_failed_items():
    patch = PatchSelection(
        patch_id="patch-1",
        x=10,
        y=20,
        level=0,
        width=512,
        height=512,
        image_path="patch_1.jpg",
    )
    results = [
        PatchResult(patch=patch, rendered_path="rendered_1.jpg", error=None),
        PatchResult(patch=patch, rendered_path=None, error=None),
        PatchResult(patch=patch, rendered_path="rendered_2.jpg", error="timeout"),
    ]

    displayable = get_displayable_results(results)

    assert len(displayable) == 1
    assert displayable[0].rendered_path == "rendered_1.jpg"


def test_build_result_option_labels_contains_patch_coordinates_and_counts():
    patch = PatchSelection(
        patch_id="patch-9",
        x=128,
        y=256,
        level=0,
        width=512,
        height=512,
        image_path="patch_9.jpg",
    )
    results = [
        PatchResult(
            patch=patch,
            boxes=[
                BoundingBox(label="Sperm", confidence=0.91, x1=1, y1=2, x2=11, y2=12),
                BoundingBox(label="Spermatocyte", confidence=0.82, x1=21, y1=22, x2=31, y2=32),
            ],
            rendered_path="rendered_patch_9.jpg",
            error=None,
        )
    ]

    labels = build_result_option_labels(results)

    assert labels == ["patch-9 | x=128, y=256 | 2 个目标"]


def test_draw_boxes_smoke(tmp_path):
    input_path = tmp_path / "input.jpg"
    output_path = tmp_path / "nested" / "output.jpg"
    Image.new("RGB", (64, 48), color="white").save(input_path, "JPEG")

    result_path = draw_boxes(
        str(input_path),
        str(output_path),
        [BoundingBox(label="Sperm", confidence=0.91, x1=5, y1=6, x2=20, y2=22)],
    )

    assert result_path == str(output_path)
    assert output_path.exists()
    assert Image.open(output_path).size == Image.open(input_path).size


def test_build_summary_text_contains_counts():
    summary = PipelineSummary(
        svs_path="sample.svs",
        patch_count=3,
        success_count=2,
        failed_count=1,
        sperm_count=4,
        spermatocyte_count=2,
    )
    text = build_summary_text(summary)
    assert "共处理 3 张 patch" in text
    assert "成功 2 张" in text
    assert "失败 1 张" in text
    assert "精子 4 个" in text
    assert "精母细胞 2 个" in text


def test_summarize_results_counts_labels():
    patch = PatchSelection(
        patch_id="patch-1",
        x=0,
        y=0,
        level=0,
        width=512,
        height=512,
        image_path="a.jpg",
    )
    results = [
        PatchResult(
            patch=patch,
            boxes=[BoundingBox(label="Sperm", confidence=0.9, x1=1, y1=1, x2=2, y2=2)],
        ),
        PatchResult(
            patch=patch,
            boxes=[BoundingBox(label="Spermatocyte", confidence=0.8, x1=3, y1=3, x2=4, y2=4)],
        ),
        PatchResult(patch=patch, boxes=[], error="timeout"),
    ]
    summary = summarize_results("sample.svs", results)
    assert summary.patch_count == 3
    assert summary.success_count == 2
    assert summary.sperm_count == 1
    assert summary.spermatocyte_count == 1
    assert summary.failed_count == 1


class FakeExtractor:
    def __init__(self, patches):
        self._patches = patches

    def extract(self, svs_path, output_dir, max_patches):
        return self._patches


class FakeClient:
    def infer_image(self, image_path):
        return [BoundingBox(label="Sperm", confidence=0.9, x1=1, y1=1, x2=10, y2=10)]


class FailingFakeClient:
    def infer_image(self, image_path):
        raise RuntimeError("timeout")


def test_demo_pipeline_run_with_fakes(tmp_path):
    img_path = tmp_path / "a.jpg"
    Image.new("RGB", (512, 512), color="white").save(img_path, "JPEG")
    patch = PatchSelection("patch-1", 0, 0, 0, 512, 512, str(img_path))
    pipeline = DemoPipeline(
        extractor=FakeExtractor([patch]),
        client=FakeClient(),
        render_dir=str(tmp_path / "render"),
    )
    results, summary = pipeline.run(svs_path="sample.svs", patch_dir=str(tmp_path / "patches"), max_patches=1)
    assert len(results) == 1
    assert results[0].error is None
    assert len(results[0].boxes) == 1
    assert results[0].rendered_path == str(tmp_path / "render" / "patch-1.jpg")
    assert Path(results[0].rendered_path).exists()
    assert summary.patch_count == 1
    assert summary.success_count == 1
    assert summary.failed_count == 0
    assert summary.sperm_count == 1


def test_demo_pipeline_run_returns_error_result_when_client_fails(tmp_path):
    img_path = tmp_path / "a.jpg"
    Image.new("RGB", (512, 512), color="white").save(img_path, "JPEG")
    patch = PatchSelection("patch-1", 0, 0, 0, 512, 512, str(img_path))
    render_dir = tmp_path / "render"
    pipeline = DemoPipeline(
        extractor=FakeExtractor([patch]),
        client=FailingFakeClient(),
        render_dir=str(render_dir),
    )

    results, summary = pipeline.run(svs_path="sample.svs", patch_dir=str(tmp_path / "patches"), max_patches=1)

    assert len(results) == 1
    assert results[0].error == "timeout"
    assert results[0].rendered_path is None
    assert not (render_dir / "patch-1.jpg").exists()
    assert summary.patch_count == 1
    assert summary.failed_count == 1
    assert summary.success_count == 0
