import json
import sys
from pathlib import Path
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from PIL import Image, ImageTk

_REPO_ROOT = Path(__file__).resolve().parents[2]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from code.svs_pai_eas_demo.core.pai_eas_client import PaiEasClient
from code.svs_pai_eas_demo.core.pipeline import DemoPipeline
from code.svs_pai_eas_demo.core.result_renderer import build_summary_text
from code.svs_pai_eas_demo.core.svs_patch_extractor import SvsPatchExtractor

_PREVIEW_MAX_SIZE = (720, 720)


def load_config(config_path: str) -> dict:
    return json.loads(Path(config_path).read_text(encoding="utf-8"))


def get_displayable_results(results):
    return [result for result in results if result.rendered_path and not result.error]


def build_result_option_labels(results):
    labels = []
    for result in results:
        labels.append(
            f"{result.patch.patch_id} | x={result.patch.x}, y={result.patch.y} | {result.total_boxes} 个目标"
        )
    return labels


class DemoApp:
    def __init__(self, root: tk.Tk, config: dict):
        self.root = root
        self.root.title("SVS PAI-EAS Demo")
        self.config = config
        self.svs_path_var = tk.StringVar()
        self.status_var = tk.StringVar(value="请选择一个 SVS 文件")
        self.result_var = tk.StringVar()
        self.preview_info_var = tk.StringVar(value="处理完成后可在这里查看结果图")
        self.summary_text = tk.Text(root, width=80, height=12)
        self.result_selector = ttk.Combobox(root, textvariable=self.result_var, state="disabled", width=60)
        self.preview_label = ttk.Label(root, text="暂无结果图", anchor="center")
        self.displayable_results = []
        self.preview_photo = None
        self._build_layout()

    def _build_layout(self):
        ttk.Entry(self.root, textvariable=self.svs_path_var, width=80).grid(row=0, column=0, padx=8, pady=8)
        ttk.Button(self.root, text="选择 SVS", command=self.choose_file).grid(row=0, column=1, padx=8, pady=8)
        ttk.Button(self.root, text="开始处理", command=self.run_pipeline).grid(row=1, column=0, padx=8, pady=8, sticky="w")
        ttk.Label(self.root, textvariable=self.status_var).grid(row=1, column=1, padx=8, pady=8, sticky="w")
        self.summary_text.grid(row=2, column=0, columnspan=2, padx=8, pady=8)
        ttk.Label(self.root, text="结果图").grid(row=3, column=0, padx=8, pady=(4, 0), sticky="w")
        self.result_selector.grid(row=4, column=0, columnspan=2, padx=8, pady=8, sticky="we")
        self.result_selector.bind("<<ComboboxSelected>>", self.on_result_selected)
        ttk.Label(self.root, textvariable=self.preview_info_var).grid(row=5, column=0, columnspan=2, padx=8, pady=(0, 8), sticky="w")
        self.preview_label.grid(row=6, column=0, columnspan=2, padx=8, pady=8)

    def _reset_preview(self, message: str):
        self.displayable_results = []
        self.result_var.set("")
        self.result_selector.configure(values=[], state="disabled")
        self.preview_info_var.set(message)
        self.preview_photo = None
        self.preview_label.configure(image="", text="暂无结果图")

    def _show_result(self, index: int):
        if index < 0 or index >= len(self.displayable_results):
            return

        result = self.displayable_results[index]
        image = Image.open(result.rendered_path).convert("RGB")
        image.thumbnail(_PREVIEW_MAX_SIZE)
        self.preview_photo = ImageTk.PhotoImage(image)
        self.preview_label.configure(image=self.preview_photo, text="")
        self.preview_info_var.set(
            f"{result.patch.patch_id} | x={result.patch.x}, y={result.patch.y} | 检出 {result.total_boxes} 个目标"
        )

    def _update_result_preview(self, results):
        displayable_results = [
            result for result in get_displayable_results(results) if Path(result.rendered_path).exists()
        ]
        if not displayable_results:
            self._reset_preview("本次处理没有可展示的结果图")
            return

        self.displayable_results = displayable_results
        labels = build_result_option_labels(displayable_results)
        self.result_selector.configure(values=labels, state="readonly")
        self.result_selector.current(0)
        self.result_var.set(labels[0])
        self._show_result(0)

    def choose_file(self):
        path = filedialog.askopenfilename(filetypes=[("SVS files", "*.svs")])
        if path:
            self.svs_path_var.set(path)

    def run_pipeline(self):
        svs_path = self.svs_path_var.get().strip()
        if not svs_path:
            messagebox.showerror("错误", "请先选择 SVS 文件")
            return

        self.status_var.set("处理中...")
        try:
            output_root = _REPO_ROOT / "code" / "svs_pai_eas_demo" / "output"
            extractor = SvsPatchExtractor(
                patch_size=self.config["patch_size"],
                thumbnail_size=self.config["thumbnail_size"],
                white_threshold=self.config["white_threshold"],
                white_pixel_threshold=self.config["white_pixel_threshold"],
            )
            client = PaiEasClient(
                endpoint=self.config["eas_endpoint"],
                token=self.config["eas_token"],
                timeout_seconds=self.config["request_timeout_seconds"],
                authorization_prefix=self.config.get("eas_authorization_prefix", ""),
                request_path=self.config.get("eas_request_path", ""),
                request_format=self.config.get("eas_request_format", "json_base64"),
                request_field=self.config.get("eas_request_field", "image_base64"),
                extra_body=self.config.get("eas_request_extra_body", {}),
                boxes_path=self.config.get("eas_response_boxes_path", "boxes"),
                box_field_map=self.config.get("eas_box_field_map"),
                content_type=self.config.get("eas_content_type"),
            )
            pipeline = DemoPipeline(
                extractor,
                client,
                render_dir=str(output_root / "rendered"),
            )
            results, summary = pipeline.run(
                svs_path=svs_path,
                patch_dir=str(output_root / "patches"),
                max_patches=self.config["max_patches"],
            )
        except Exception as exc:
            self.status_var.set("处理失败，请检查配置或输入文件")
            self._reset_preview("处理失败，未生成可展示的结果图")
            messagebox.showerror("错误", f"处理失败：{exc}")
            return

        self.summary_text.delete("1.0", tk.END)
        self.summary_text.insert("1.0", build_summary_text(summary))
        self._update_result_preview(results)
        self.status_var.set("处理完成")

    def on_result_selected(self, _event):
        current_index = self.result_selector.current()
        if current_index >= 0:
            self._show_result(current_index)


def main() -> None:
    root = tk.Tk()
    config = load_config(str(_REPO_ROOT / "code" / "svs_pai_eas_demo" / "config.json"))
    DemoApp(root, config)
    root.mainloop()


if __name__ == "__main__":
    main()
