# AI Agent Loop 从入门到精通

> 一本"能跑起来"的技术书：从二十行骨架到能真干活的 Agent。

这本书用 **Quarto + Jupyter Notebook** 编写。概念用文字（`.qmd`）讲，实验用**能真跑**的代码（`.ipynb`）讲，两者放在同一份源里。构建时每一段实验代码都会被真正执行一遍——**跑不通，书就出不来**。你读到的每一个运行结果，都是构建时真实跑出来的。

一句话主旨：**所谓 AI Agent，核心就是一个"思考—行动—观察"的循环（Loop）。** 本书把这个循环彻底讲透，从最小骨架一路加料到能扛生产的 Agent，并对照真实开源框架 [nanobot](https://github.com/walterfan) 看它把每一环做成了什么样。

- 在线阅读（GitHub Pages / 自建）或本地 `quarto preview`
- 三种运行方式：本地 JupyterLab、书页就地运行（Thebe）、免安装在线（Binder）

---

## 目录（Table of Contents）

采用**爬坡式**结构，`.qmd` 为概念章，`.ipynb` 为可运行实验：

| # | 章节 | 类型 | 内容 |
|---|---|---|---|
| — | 前言 `index.qmd` | 文字 | 本书缘起、怎么读、如何运行 |
| **第一部分 · 理解循环** | | | |
| 01 | Agent 到底是个啥 | 文字 | 破除神秘感：Agent 的四个零件 |
| 02 | Loop 的原理 | 文字 | 思考-行动-观察循环 + Mermaid 时序图 |
| **第二部分 · 亲手搭建** | | | |
| 03 | 实验一 · 最小骨架 | 🔬 可跑 | 二十行看清"循环"本身（假模型，不联网） |
| 04 | 实验二 · 安全工具 | 🔬 可跑 | 工作区边界内的文件工具，让模型"越不了界" |
| 05 | 实验三 · 接真模型 | 🔬 可跑 | 真实 LLM 决策 + 稳健解析（需 API Key） |
| 06 | 实验四 · 记忆 | 🔬 可跑 | 短期滚动 + 长期落盘，让模型"记得住事" |
| 07 | 实验五 · 规划与验收 | 🔬 可跑 | 先规划，再用验收关把关，让模型"蒙不了混" |
| 08 | 实验六 · 完整 Agent | 🔬 可跑 | 六环合体，跑通真实翻译任务（需 API Key） |
| **第三部分 · 走向生产** | | | |
| 09 | 架构与部署 | 文字 | 微服务拆分 + K8s 部署（Mermaid） |
| 10 | 生产化陷阱清单 | 文字 | 成本 / 可靠性 / 安全 / 可观测性 |
| 11 | 从玩具到生产 | 🔬 可跑 | 打开 nanobot 引擎盖，四组对比 demo |
| — | 参考文献 `references.qmd` | 文字 | 引用与延伸阅读 |

> **一句话记住 Agent Loop 的工程要点：** 循环好写，难的是让模型**越不了界、记得住事、蒙不了混**。

---

## 构建工具（Tools）

| 工具 | 作用 | 安装 |
|---|---|---|
| [**Quarto**](https://quarto.org/) | 出版系统：执行代码 + 出 HTML/PDF/EPUB | `brew install --cask quarto` |
| [**uv**](https://docs.astral.sh/uv/) | Python 依赖与虚拟环境管理 | `brew install uv` |
| **Jupyter 内核** | 执行 `.ipynb` 里的 Python 代码 | 随依赖装好，再注册 `agentloop` 内核 |
| [**Thebe**](https://thebe.readthedocs.io/) | 让书页里的代码块就地可运行 | 已内置于 `thebe/`，无需单独装 |
| [**Binder**](https://mybinder.org/) | 免安装的在线运行环境 | 已内置于 `binder/`，无需单独装 |
| **TinyTeX**（可选） | 出 PDF 需要的轻量 LaTeX | `quarto install tinytex` |

依赖声明在 `pyproject.toml`，精确版本锁在 `uv.lock`。**不需要**手动 `pip install`——`uv sync` 一步到位。

---

## 快速开始（3 步跑起来）

```bash
# 0. 前置：装 Quarto 与 uv
brew install --cask quarto
brew install uv

# 1. 装依赖（uv 自动建 .venv 并装上本地 agentlib）
uv sync

# 2. 注册 Jupyter 内核（_quarto.yml 指定用它）
uv run python -m ipykernel install --user --name agentloop --display-name "Python (agentloop)"

# 3. 配置大模型端点（运行实验三/五/六需要；复制样例后填 key）
cp .env.example .env
#   编辑 .env：LLM_BASE_URL / LLM_API_KEY / LLM_MODEL
```

> 实验一、二、四用**确定性假模型**，不联网、不花钱，没有 API Key 也能跑。实验三/五/六才调真实大模型。

---

## 怎么读这本书（三种方式）

### 方式 A · 边读边跑（推荐，一条命令）

一条命令同时起「本地内核 + 书网站」，然后在书页里点按钮就地运行代码：

```bash
./start.sh                    # 起 内核(:8888) + 书网站(:4848)，后台运行
#   内网自签证书端点：LLM_VERIFY_TLS=0 ./start.sh
```

看到 `🎉 就绪！` 后，浏览器打开 **http://localhost:4848**：

1. 在任意章节页顶部点 **「▶ 让本页代码可运行」**
2. 每个代码块下方出现 **run** 按钮，点它就在你本地内核里执行
3. 想一键跑完整页，点 **「▶ 运行本页全部」**（从上到下依次执行，避免漏跑前面的定义格）

读完停掉服务：

```bash
./stop.sh
```

（`start.sh` 后台运行两个服务，日志与 PID 存于 `.run/`。想手动分两个终端启动见下面"进阶"。）

### 方式 B · 直接开 Notebook

专心做实验时，直接用 JupyterLab 打开 `.ipynb` 逐格运行：

```bash
uv run jupyter lab
```

打开任一实验，确认内核为 **Python (agentloop)**，从上到下逐格运行。

### 方式 C · 免安装在线运行（Binder）

不想在本地装环境？点徽章拉起在线 Jupyter，所有实验点开即跑：

[![Launch Binder](https://mybinder.org/badge_logo.svg)](https://mybinder.org/v2/gh/walterfan/agent-loop-tutorial/master)

- 实验一、二、四开箱即跑；实验三/五/六会**交互式提示你填自己的** key（只留在你的会话里）。
- ⚠️ 公共 Binder 只能访问公网端点（如 OpenAI 官方），连不通公司内网网关。

---

## 构建产物（出网站 / PDF / EPUB）

```bash
# 边写边看（本地预览，自动刷新）
QUARTO_PYTHON="$PWD/.venv/bin/python" quarto preview

# 一键构建全套
QUARTO_PYTHON="$PWD/.venv/bin/python" quarto render            # HTML + PDF + EPUB
# 只出某一种
QUARTO_PYTHON="$PWD/.venv/bin/python" quarto render --to html  # 最快，无需 LaTeX
QUARTO_PYTHON="$PWD/.venv/bin/python" quarto render --to pdf   # 需要 LaTeX：quarto install tinytex
```

产物在 `_book/`（`index.html` 用浏览器直接打开）。

---

## 目录结构

```text
agent-loop-tutorial/
├── _quarto.yml              # 全书总控：章节顺序 + 导出格式(HTML/PDF/EPUB)
├── index.qmd                # 前言
├── 01..02 *.qmd             # 概念章
├── 03..08 *.ipynb           # 可运行实验（最小骨架 → 完整 Agent）
├── 09..10 *.qmd             # 架构 / 生产化陷阱
├── 11-from-toy-to-production.ipynb   # nanobot 生产模式对比（可跑 demo）
├── references.qmd / .bib    # 参考文献
├── cover.png                # 封面
├── agentlib/                # 配套参考实现库（各章共用）
│   ├── tools.py             #   工作区边界内的安全文件工具
│   ├── memory.py            #   短期/长期记忆
│   ├── llm.py               #   OpenAI 兼容客户端 + Mock 客户端
│   ├── parsing.py           #   把模型自由文本解析成结构化 Action
│   ├── agent.py             #   思考-行动-观察-验收 主循环
│   ├── notebook.py          #   Notebook 配置助手(本地读 .env / 在线交互填 key)
│   └── production.py        #   生产模式最小实现(状态机/并发工具批/token 预算)
├── thebe/                   # 就地运行：把书页代码块连本地内核
│   ├── thebe-config.html    #   Thebe 连接配置
│   ├── thebe-init.html      #   页面“运行本页代码 / 运行本页全部”按钮
│   └── start-kernel.sh      #   启动带 CORS/token 的本地内核服务器
├── binder/                  # 在线运行：Binder 环境配置
│   ├── requirements.txt / runtime.txt / postBuild
├── workspace/input_en.md    # 实验用素材
├── start.sh / stop.sh       # 一键启停 内核 + 书网站
├── pyproject.toml / uv.lock # uv 依赖声明与版本锁
├── .env.example             # 大模型配置样例（复制为 .env）
└── _book/                   # 构建产物（被 .gitignore 忽略）
```

---

## 进阶

<details>
<summary>手动分两个终端启动（等价于 ./start.sh）</summary>

```bash
# 终端 1：内核服务器（自动读 .env）
./thebe/start-kernel.sh
#   内网自签证书端点：LLM_VERIFY_TLS=0 ./thebe/start-kernel.sh

# 终端 2：书网站
QUARTO_PYTHON="$PWD/.venv/bin/python" quarto preview
```
</details>

<details>
<summary>用 uv 管理依赖的常用命令</summary>

```bash
uv sync                 # 按 uv.lock 装齐依赖
uv add <package>        # 新增依赖（更新 pyproject.toml + uv.lock）
uv remove <package>     # 移除依赖
uv lock --upgrade       # 升级依赖并刷新锁文件
uv run <cmd>            # 在项目环境里执行命令（免手动 activate）
```

`agentlib` 以可编辑方式安装——改 `agentlib/` 下的代码立即生效。
</details>

<details>
<summary>直接调用 agentlib 写你自己的 Agent</summary>

```python
from pathlib import Path
from agentlib import Agent, LLMClient, LLMConfig

agent = Agent(
    workspace=Path("./workspace"),
    llm=LLMClient(LLMConfig.from_env()),   # 从 .env / 环境变量读配置
    max_steps=12, enable_long_memory=True, verbose=True,
)
print(agent.run("Read input_en.md, translate it into Chinese, save to output_zh.md"))
```

不联网、纯讲循环时用假模型（不花钱、结果可复现）：

```python
from agentlib import Agent, MockLLMClient
mock = MockLLMClient([
    '{"action":"tool","tool_name":"read_file","tool_args":{"path":"input_en.md"}}',
    '{"action":"tool","tool_name":"write_file","tool_args":{"path":"output_zh.md","content":"你好世界"}}',
    '{"action":"final","final_text":"Done."}',
])
Agent(Path("./workspace"), mock, enable_long_memory=False).run("translate input_en.md to output_zh.md")
```
</details>

---

## 常见问题

- **`quarto` 找不到内核 `agentloop`？** 重跑快速开始第 2 步的 `uv run python -m ipykernel install ...`。
- **`quarto` 用错了 Python / 找不到 `agentlib`？** 构建时带上 `QUARTO_PYTHON="$PWD/.venv/bin/python"`。
- **书页点了"运行"没反应？** 确认 `./start.sh`（或 `./thebe/start-kernel.sh`）正在运行（内核 `:8888`）。
- **实验三/五/六报 401 / 连接错误？** 检查 `.env` 的 `LLM_API_KEY` / `LLM_BASE_URL`；自签证书端点设 `LLM_VERIFY_TLS=0`。
- **构建太慢？** `_quarto.yml` 已开 `freeze: auto` + `cache: true`，只有改动的 Notebook 才重跑；强制全量删 `_freeze/`。

---

## 许可与作者

作者：**Walter Fan** · [www.fanyamin.com](https://www.fanyamin.com)

本仓库**双许可**（详见 [`LICENSE`](LICENSE)）：

- **代码**（`agentlib/`、脚本、配置、Notebook 里的代码单元）—— [Apache License 2.0](LICENSE-APACHE)，可自由使用、修改、再分发（含商用）。
- **书稿内容**（章节正文、图、封面、Notebook 里的讲解文字）—— [CC-BY-NC-ND 4.0](https://creativecommons.org/licenses/by-nc-nd/4.0/)（[`LICENSE-CC-BY-NC-ND`](LICENSE-CC-BY-NC-ND)），署名、非商业、禁止演绎。

配套参考实现脱胎于开源项目 [lazy-rabbit-agent](https://github.com/walterfan)；生产模式对比取材自 [nanobot](https://github.com/walterfan)。
