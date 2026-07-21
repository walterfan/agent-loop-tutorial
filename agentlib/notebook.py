"""Notebook 里配置大模型的小助手，兼顾三种场景：

1. **本地 / CI 构建**：从 `.env` 或环境变量读配置，静默、不打扰。
2. **Binder / Colab 等在线环境**：没有 `.env` 时，交互式提示读者填自己的
   `base_url / api_key / model`——密钥只留在读者自己的会话里，绝不进仓库。
3. **无人值守的 headless 渲染**：既没有 `.env` 又没有可交互终端时，
   **不阻塞**，直接返回未配置状态，让 `quarto render` 不会卡死等输入。

用法（在 notebook 顶部一格）::

    from agentlib.notebook import ensure_llm_config
    ready = ensure_llm_config()   # 返回 True 表示已配好，可以调真实模型
"""

from __future__ import annotations

import os
import sys
from pathlib import Path


def load_env(path: str = ".env") -> None:
    """把 .env 里的 KEY=VALUE 载入环境变量（非破坏式：已存在的不覆盖）。"""
    p = Path(path)
    if not p.exists():
        return
    for line in p.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))


def _can_prompt() -> bool:
    """当前是否处在"能向用户提问"的交互式环境。

    Binder/Colab/Jupyter 里 stdin 是可交互的；`quarto render` 这类
    无人值守进程通常不可交互，此时不应弹出 input() 把构建卡住。
    """
    try:
        return sys.stdin is not None and sys.stdin.isatty()
    except Exception:  # noqa: BLE001
        return False


def _is_live_jupyter() -> bool:
    """是否是"有真人坐在前面"的 Jupyter 会话（Binder/Colab/本地 Lab）。

    关键区分：`quarto render` / nbclient / papermill 也在 IPython 内核里执行，
    但它们把 ``allow_stdin`` 设为 False——此时 input() 会立刻抛错而不是等人，
    绝不能在这种无人值守渲染里弹提示，否则构建会失败/卡住。
    """
    try:
        ip = get_ipython()  # type: ignore[name-defined]
    except NameError:
        return False
    if ip is None:
        return False
    # ZMQ 内核（真正的 Jupyter 前端）才有 kernel；且需允许 stdin。
    kernel = getattr(ip, "kernel", None)
    if kernel is None:
        return False
    allow_stdin = getattr(kernel, "_allow_stdin", None)
    # nbclient/quarto 执行时 _allow_stdin=False；真人会话为 True。
    return bool(allow_stdin)


def ensure_llm_config(env_path: str = ".env", allow_prompt: bool = True) -> bool:
    """确保 LLM 配置就位，返回是否已配好 API Key。

    优先级：环境变量 > .env 文件 > 交互式询问（仅在可交互时）。
    """
    load_env(env_path)

    # 已经有 key（来自环境变量或 .env）就直接用
    if os.environ.get("LLM_API_KEY"):
        _report()
        return True

    # 在线环境（Binder/Colab）里没配 key —— 交互式请读者填
    can_interact = allow_prompt and (_is_live_jupyter() or _can_prompt())
    if can_interact:
        print("未检测到 LLM 配置。请填入你自己的 OpenAI 兼容端点（留空则跳过）：")
        try:
            base = input("  LLM_BASE_URL [https://api.openai.com/v1]: ").strip()
            model = input("  LLM_MODEL [gpt-4o-mini]: ").strip()
            key = _read_secret("  LLM_API_KEY (输入不回显): ")
        except (EOFError, KeyboardInterrupt):
            print("\n已跳过 LLM 配置。")
            return False
        if key:
            os.environ["LLM_API_KEY"] = key
            os.environ["LLM_BASE_URL"] = base or "https://api.openai.com/v1"
            os.environ["LLM_MODEL"] = model or "gpt-4o-mini"
            _report()
            return True
        print("未提供 API Key，跳过真实模型调用。")
        return False

    # headless 渲染：不阻塞
    print(
        "未检测到 LLM 配置，且当前非交互环境——跳过真实模型调用。\n"
        "如需运行本实验：本地请在 .env 填入 LLM_API_KEY；"
        "在线（Binder/Colab）请在交互模式下重跑此格并填入你的 key。"
    )
    return False


def _read_secret(prompt: str) -> str:
    """尽量不回显地读取密钥；拿不到 getpass 就退回普通 input。"""
    try:
        import getpass

        return getpass.getpass(prompt).strip()
    except Exception:  # noqa: BLE001
        try:
            return input(prompt).strip()
        except (EOFError, KeyboardInterrupt):
            return ""


def _report() -> None:
    print("LLM_BASE_URL =", os.environ.get("LLM_BASE_URL", "(默认 https://api.openai.com/v1)"))
    print("LLM_MODEL    =", os.environ.get("LLM_MODEL", "(默认 gpt-4o-mini)"))
    print("API Key 已配置 :", bool(os.environ.get("LLM_API_KEY")))
