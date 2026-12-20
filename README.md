# shot2latex

截图 → LaTeX 公式识别工具（Windows 本地运行，v0.0.1）。

打开网页，上传或直接 `Ctrl+V` 粘贴公式截图，右侧立刻得到 LaTeX 源码，一键复制后粘到 Word（`Alt+=`）、MathType、Typora、Overleaf 即可渲染。

- 识别在**本机**完成，图片不上传任何服务器。
- 默认引擎 `RapidLaTeX-OCR`（ONNX，开源免费，CPU 可跑）。
- 引擎可插拔：`pix2tex`、任意 OpenAI 兼容的视觉大模型 API 都能切换。

## 环境要求

- Windows 11
- Python 3.11（`py -3.11 --version` 能查到即可）
- 首次安装依赖需要联网（走清华 PyPI 镜像）
- 首次识别会下载本地模型（约几十 MB，缓存在 `models/`）

## 安装与启动

1. 双击 `start.bat`。
2. 首次运行会自动创建 `.venv`、安装依赖、启动服务并打开 <http://127.0.0.1:8000>。
3. 之后每次只需双击 `start.bat`。关闭窗口或按 `Ctrl+C` 停止服务。

手动方式：

```bat
py -3.11 -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt -i https://pypi.tuna.tsinghua.edu.cn/simple
.venv\Scripts\python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

### 准备识别模型（约 171MB，只需一次）

模型权重只发布在 GitHub Release，国内网络经常下不动。三种办法任选：

**办法 1：让程序自己下（网络能通时）**

```bat
.venv\Scripts\python fetch_models.py
REM 有可用代理镜像时：
.venv\Scripts\python fetch_models.py --mirror https://your-proxy.example/
REM 或者先设系统代理：
set HTTPS_PROXY=http://127.0.0.1:7890
.venv\Scripts\python fetch_models.py
```

**办法 2：手动下载后放进目录（最稳）**

从 `https://github.com/RapidAI/RapidLaTeXOCR/releases/download/v0.0.0/` 下载这 4 个文件，
放进 `models\rapid_latex\`，文件名不要改：

| 文件 | 大小 |
|---|---|
| `image_resizer.onnx` | 37.2 MB |
| `encoder.onnx` | 84.9 MB |
| `decoder.onnx` | 48.6 MB |
| `tokenizer.json` | 24 KB |

**办法 3：先切到 LLM 引擎**，见下文「接入大模型 API」。

放好权重后自检一次（不启动网页）：

```bat
.venv\Scripts\python self_test.py
```

## 使用

| 操作 | 说明 |
|---|---|
| 点击上传 | 点虚线框，选 png / jpg / bmp（≤10MB） |
| 拖拽 | 把图片文件拖进虚线框 |
| Ctrl+V | 先截图（`Win+Shift+S`、微信、QQ、Snipaste 均可），在页面上直接粘贴 |
| 复制 LaTeX | 点"复制 LaTeX"，到 Word 里 `Alt+=` 打开公式框粘贴 |

识别结果可以手工修改，改完预览和复制都跟着更新。一图一公式，多公式请分开截图。

## 切换识别引擎

配置文件 `config.json`（首次运行由 `config.example.json` 自动生成，已加入 .gitignore）：

```json
{ "engine": "rapid_latex" }
```

可选值：`rapid_latex`（默认）、`pix2tex`、`llm_vision`。改完重启 `start.bat`。
也可以临时在网页右上角的"识别引擎"下拉里切换（仅本次会话生效）。

### 启用 pix2tex

```bat
.venv\Scripts\python -m pip install "pix2tex[gui]" -i https://pypi.tuna.tsinghua.edu.cn/simple
```

体积约 2GB+（PyTorch），首次运行还要下载约 1GB 权重，CPU 上单张 3~10 秒。质量通常略优于 ONNX 版。

### 接入大模型 API（llm_vision）

```json
"llm_vision": {
  "base_url": "https://api.deepseek.com/v1",
  "api_key": "",
  "model": "你的视觉模型名",
  "timeout": 60
}
```

- `api_key` 建议不要写进文件，改用环境变量：`set SHOT2LATEX_LLM_API_KEY=sk-xxx` 后再启动 `start.bat`。
- `base_url` 填 OpenAI 兼容地址（结尾不带 `/chat/completions`）。DeepSeek、通义千问、智谱等都可以，只要模型支持图片输入。
- 前端永远拿不到 key，`/api/status` 只返回 `has_key: true/false`。

## 配置项

| 环境变量 | 作用 |
|---|---|
| `SHOT2LATEX_ENGINE` | 覆盖 `config.json` 里的引擎名 |
| `SHOT2LATEX_PORT` | 覆盖监听端口（默认 8000） |
| `SHOT2LATEX_LLM_API_KEY` | LLM 引擎的 API Key |
| `SHOT2LATEX_AUTO_DOWNLOAD` | 设 `0` 关闭模型自动下载，缺文件时直接报错并给出路径 |
| `SHOT2LATEX_MODEL_MIRROR` | 额外模型下载镜像前缀，逗号分隔，优先于内置镜像 |

`start.bat` 会把 `HF_HOME`、`HF_HUB_CACHE`、`TORCH_HOME`、`PIP_CACHE_DIR` 全部指向项目内的
`models/` 与 `.pip-cache/`，保证不在本文件夹之外产生缓存文件。

## 目录结构

```
shot2latex/
├─ app/                # FastAPI 后端
│  ├─ main.py          # 路由 / 校验 / warmup
│  ├─ config.py        # 配置与环境变量
│  ├─ preprocess.py    # 透明底→白底、缩放
│  ├─ postprocess.py   # LaTeX 清洗
│  └─ engines/         # 引擎注册表与适配器
├─ web/                # 前端页面（原生 HTML/CSS/JS + KaTeX）
├─ models/             # 模型缓存（gitignore）
├─ config.example.json
├─ requirements.txt
├─ start.bat
├─ fetch_models.py     # 单独下载模型权重
├─ self_test.py        # 不启服务，直接跑一张图自检
└─ PLAN.md             # v0.0.1 实现计划
```

## 接口

| 方法 | 路径 | 说明 |
|---|---|---|
| `GET` | `/` | 网页 |
| `GET` | `/api/status` | 引擎状态、可用引擎列表、脱敏配置 |
| `GET` | `/api/engines` | 可用引擎列表 |
| `POST` | `/api/recognize` | `multipart/form-data`：`file`，可选 `engine` |

返回示例：

```json
{ "latex": "\\sigma(x)=\\frac{F_{N}(x)}{A(x)}", "engine": "rapid_latex", "elapsed_ms": 812 }
```

## 常见问题

**页面提示"无法连接本地服务"**
`start.bat` 的窗口还开着吗？被关了或报错就重开一次。

**Ctrl+V 没反应**
用 `Win+Shift+S` 截完图后要确认截图已进入剪贴板（部分工具需要点复制）；也可以直接点上传。

**8000 端口被占用**
`set SHOT2LATEX_PORT=8010` 后重新运行 `start.bat`，浏览器打开 <http://127.0.0.1:8010>。

**首次识别很慢 / 卡住**
模型正在下载，缓存在 `models/`，下载完成后就快了。若下载失败，把报错发给助手，或按上文「准备识别模型」手动放文件。

**启动就崩、没有任何报错（退出码 -1073741819）**
`onnxruntime` 新版在部分 CPU 上会直接崩溃。本仓库已固定 `onnxruntime>=1.17,<1.20`；若你手动升级过，执行
`.venv\Scripts\python -m pip install "onnxruntime==1.19.2"` 降回来。

**`ModuleNotFoundError: No module named 'requests'`**
`rapid_latex_ocr` 隐式依赖 `requests`，已在 `requirements.txt` 中声明；重跑
`.venv\Scripts\python -m pip install -r requirements.txt -i https://pypi.tuna.tsinghua.edu.cn/simple`。

**`'tokenizers.Tokenizer' object has no attribute 'decode'`**
`tokenizers` 1.x 删了这个方法，`requirements.txt` 已固定 `tokenizers<1.0`；
执行 `.venv\Scripts\python -m pip install "tokenizers<1.0" -i https://pypi.tuna.tsinghua.edu.cn/simple`。

**识别结果不对**
换更清晰、更大的截图；避免多行公式、手写体、彩色/透明背景图。结果框可以直接手改。
经过二次压缩的 JPEG（微信/QQ 转发、低质量另存）掉精度很明显，建议直接用 `Win+Shift+S` 截图或原始 PNG。

**`start.bat` 里显示乱码**
`start.bat` 本身是纯 ASCII + CRLF，输出英文。若仍看到乱码，是控制台代码页问题，可在文件首行后加 `chcp 65001`，或直接看网页里的中文提示。

**`start.bat` 报 `xxx 不是内部或外部命令` 或服务没起来**
说明 `.bat` 被编辑器改存成 UTF-8 了（cmd 按 GBK 解析批处理会切断命令）。用记事本另存为 ANSI 编码，或重新从仓库取一份。

**粘到 Word 里没变成公式**
Word 需要先在公式框里（`Alt+=`）粘贴；纯文本编辑器只能得到 LaTeX 源码，这是正常的。

## Roadmap

- PDF / 多页批量识别
- 多公式自动拆分
- 手写板输入
- 识别历史与收藏
- Markdown 混排模式

## 说明

- 本项目仅在本机运行，服务只监听 `127.0.0.1`，没有账号与云端存储。
- 默认引擎 [RapidLaTeX-OCR](https://github.com/RapidAI/RapidLatexOCR) 基于开源 LaTeX-OCR 模型；`pix2tex` 为 MIT 许可；KaTeX 为 MIT 许可。使用大模型 API 时请遵守对应服务商的条款。
- 版本 v0.0.1。
