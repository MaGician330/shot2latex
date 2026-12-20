# shot2latex v0.0.1 实现计划

## Goal

在 `D:\MaG\Python\MyPythonProject\shot2latex` 内交付一个可用的公式识别工具：

- 打开网页 → 点击上传 / 拖拽 / `Ctrl+V` 粘贴公式截图 → 自动识别 → 右侧显示渲染预览 + LaTeX 源码 → 一键复制 LaTeX。
- 复制出的 LaTeX 粘到 Word（`Alt+=` 公式框）、MathType、Typora、Overleaf 可直接渲染成公式。
- 识别默认走**本地开源免费**引擎，引擎可插拔，后续可在 `config.json` 里切到 pix2tex / Pix2Text / LLM 视觉 API。

## Scope / Non-goals

**Scope（v0.0.1）**
- Windows 11 本地运行，服务只监听 `127.0.0.1`。
- 单张图片、单个公式（一张图一张结果）。
- 引擎：`rapid_latex`（默认，ONNX）、`pix2tex`（可选，代码就位、按需安装依赖）、`llm_vision`（可选，OpenAI 兼容接口）。

**Non-goals（本版不做）**
- PDF 上传、多页、批量队列、手写板、文档/Markdown 混排识别、AI 智能编辑/增强、MathML 复制、历史记录、账号体系、公网部署。

## 架构

```
浏览器(web/)  --HTTP multipart-->  FastAPI(app/main.py)  -->  Engine(engines/*)  -->  LaTeX
                                     preprocess(PIL)          postprocess(清洗)
```

## 引擎可插拔

- `app/engines/base.py`：`OcrEngine` 抽象（`name` / `recognize(image)` / `warmup()`）。
- `app/engines/__init__.py`：引擎注册表 + 懒加载单例；依赖缺失时标记不可用而不是崩溃。
- `rapid_latex.py`：`rapid_latex_ocr` 的 `LatexOCR`，CPU ONNX。
- `pix2tex_engine.py`：`pix2tex.cli.LatexOCR`，未安装依赖时 `available=false`。
- `llm_vision.py`：OpenAI 兼容 `chat/completions`，`image_url` 传 base64；system prompt 约束只输出 LaTeX。
- 切换：改 `config.json` 的 `"engine"`；前端也可临时切换（仅内存生效）。

## 目录结构

```
shot2latex/
├─ PLAN.md
├─ app/{main.py, config.py, preprocess.py, postprocess.py, engines/...}
├─ web/{index.html, app.js, style.css, vendor/katex/**}
├─ models/            # 模型缓存（gitignore）
├─ .venv/             # 项目内虚拟环境（gitignore）
├─ requirements.txt
├─ config.example.json
├─ start.bat
├─ README.md
└─ .gitignore
```

## 执行顺序

0. 导出本计划为 `PLAN.md`。
1. preflight（Python 版本 / 端口 / 镜像）。
2. 骨架：目录、requirements、.gitignore、config.example.json。
3. venv + 依赖安装（需确认，走清华源，缓存目录内收）。
4. config / preprocess / postprocess。
5. engines（base + 注册表 + rapid_latex + pix2tex + llm_vision）。
6. main.py 路由与校验。
7. 首次运行取模型（需确认）。
8. 前端页面与交互；KaTeX 本地化（需确认）。
9. start.bat。
10. README.md。
11. 验收。

## 验收

| 项 | 通过标准 |
|---|---|
| 依赖可导入 | `import fastapi, onnxruntime, rapid_latex_ocr` 成功 |
| 引擎可用 | `GET /api/status` 返回 `ready: true` |
| 端到端识别 | `公式.png` → LaTeX 语义等价于 `\sigma(x)=\frac{F_{N}(x)}{A(x)}` |
| 点击上传 | 左图右结果同时出现 |
| Ctrl+V 粘贴 | 自动预览并开始识别 |
| 复制 | 粘到 Word `Alt+=` / Typora 渲染正确 |
| 异常 | 非图片、超大文件、后端未启动均有中文提示 |
| 二次启动 | 不再下载模型，5s 内可识别 |

## 风险（Prompt 未提及，执行中需注意）

- 第三方库默认把模型写到 `C:\Users\<u>\.cache`，违反"只能写本项目"：用 `HF_HOME` 等环境变量收进 `models\`；做不到则请用户决定。
- pip 全局缓存同样越界：用 `--cache-dir .\.pip-cache` 或 `PIP_NO_CACHE_DIR=1`。
- 模型下载可能被墙：优先 `HF_ENDPOINT=https://hf-mirror.com`，仍失败请用户选。
- `numpy` 2 与 `rapid_latex_ocr` 兼容性：必要时固定 `numpy<2`。
- 引擎只认公式，不支持中文/表格；手写、超宽多行公式易错，前端保留可编辑 textarea 兜底。
- 一图一公式：多公式截图可能拼接错误。
- 首包冷启动 3–8s：后端 warmup + 前端提示。
- 安全：仅监听 `127.0.0.1`，限制大小与 MIME，`config.json`（含 key）必须 gitignore，日志不打 key。
- KaTeX 未本地化成功时降级为纯文本预览，不影响复制。

## 回滚

- 全部为新增文件，无系统级安装（不全局 pip install、不写注册表、不改 PATH）。
- 删除 `app/`、`web/`、`models/`、`.venv/`、`.pip-cache/` 及新增的根文件即可；或 `git checkout -- shot2latex` + `git clean -fd shot2latex`。
