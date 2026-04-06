# SVS PAI-EAS Demo

独立演示模块：从单个 `SVS` 切片提取代表性 patch，调用 `PAI-EAS` 单图推理服务，并在本地界面中展示检测摘要和结果图。

## 运行步骤

以下命令都从仓库根目录执行。

1. 将 `code/svs_pai_eas_demo/config.example.json` 复制为 `code/svs_pai_eas_demo/config.json`
2. 填入真实的 `PAI-EAS` 调用信息
3. 安装依赖：`python -m pip install -r code/svs_pai_eas_demo/requirements.txt`
4. 启动程序：`python code/svs_pai_eas_demo/app.py`
5. 在界面中选择一个 `SVS` 文件并开始处理

## 演示前检查

1. `config.json` 已填写真实的 `PAI-EAS` 地址和令牌
2. 固定 `SVS` 样例可以在本机打开
3. `PAI-EAS` 在线服务可访问
4. 已提前保存一份结果截图或录屏，便于断网兜底

## 配置

常用字段说明：

- `eas_endpoint`：EAS 提供的基础地址
- `eas_token`：调用信息里的 Token
- `eas_authorization_prefix`：如果真实接口要求 `Bearer <token>`，这里填 `Bearer`
- `eas_request_path`：真实接口需要拼接的路径
- `eas_request_format`：当前支持 `json_base64`、`raw_binary` 和 `gradio_sse`
- `eas_request_field`：`json_base64` 模式下图像字段名，默认 `image_base64`
- `eas_request_extra_body`：接口需要的额外 JSON 字段
- `eas_content_type`：默认 `application/json`
- `eas_response_boxes_path`：框列表所在路径，支持点路径
- `eas_box_field_map`：框字段名映射

当前模板已按 `Gradio SSE` 模式预填：

- 上传：`/gradio_api/upload`
- 入队：`/gradio_api/queue/join`
- 结果流：`/gradio_api/queue/data?session_hash=...`

## 测试

```powershell
python -m pytest code/svs_pai_eas_demo/tests
```

## 换电脑测试清单

1. 克隆仓库并进入目录
2. 执行：
   `python -m pip install -r code/svs_pai_eas_demo/requirements.txt`
3. 执行：
   `Copy-Item code/svs_pai_eas_demo/config.example.json code/svs_pai_eas_demo/config.json`
4. 填写 `config.json` 中真实的 `PAI-EAS` 配置
5. 执行：
   `python -m pytest code/svs_pai_eas_demo/tests`
6. 执行：
   `python code/svs_pai_eas_demo/app.py`
7. 在界面中选择本机 `SVS` 文件并开始处理

预期结果：

- 自动化测试通过
- 界面能显示摘要
- 界面能显示并切换结果图
