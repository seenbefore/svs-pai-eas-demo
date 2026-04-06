# SVS PAI-EAS Demo

这是一个可独立迁移的最小演示仓库，用于：

- 从单个 `SVS` 文件提取代表性 patch
- 调用阿里云 `PAI-EAS` 在线推理服务
- 在本地 `Tkinter` 界面中查看摘要和结果图

## 目录结构

```text
svs-pai-eas-demo/
├── README.md
├── .gitignore
└── code/
    ├── __init__.py
    └── svs_pai_eas_demo/
        ├── app.py
        ├── README.md
        ├── requirements.txt
        ├── config.example.json
        ├── core/
        ├── tests/
        └── output/
```

## 快速开始

1. 安装依赖：
  `python -m pip install -r code/svs_pai_eas_demo/requirements.txt`
2. 复制配置模板：
  `Copy-Item code/svs_pai_eas_demo/config.example.json code/svs_pai_eas_demo/config.json`
3. 编辑 `code/svs_pai_eas_demo/config.json`，填入真实的 `PAI-EAS` 地址和 `token`
4. 启动界面：
  `python code/svs_pai_eas_demo/app.py`
5. 选择一个本机 `SVS` 文件并开始处理

## 测试

```powershell
python -m pytest code/svs_pai_eas_demo/tests
```

## 上传 GitHub 前注意

- 不要提交 `code/svs_pai_eas_demo/config.json`
- 不要提交本地 `SVS` 样本、输出结果图和缓存目录
- 建议先在本机跑通一次测试再推送

