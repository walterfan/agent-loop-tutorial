"""大模型客户端：真实 OpenAI 兼容端 + 确定性 Mock。

- :class:`LLMClient` 走真实的 OpenAI 兼容接口（从环境变量读配置，绝不硬编码密钥）。
- :class:`MockLLMClient` 是一个"会按脚本演戏"的假模型，用于讲解和单元测试：
  它让读者在没有 API Key 的情况下也能把循环的每一步看清楚。

本书正文的 Notebook 默认走真实模型；MockLLMClient 主要在讲"循环骨架"时登场。
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from typing import Callable, Dict, List, Optional

try:  # 真实依赖，缺失也不影响 Mock 路径。
    import httpx
    from openai import OpenAI
except ImportError:  # pragma: no cover
    httpx = None  # type: ignore
    OpenAI = None  # type: ignore


@dataclass
class LLMConfig:
    """从环境变量装配的大模型配置。"""

    base_url: str = "https://api.openai.com/v1"
    model: str = "gpt-4o-mini"
    api_key: str = ""
    temperature: float = 0.2
    verify_tls: bool = True

    @classmethod
    def from_env(cls) -> "LLMConfig":
        return cls(
            base_url=os.environ.get("LLM_BASE_URL", "https://api.openai.com/v1").strip().rstrip("/"),
            model=os.environ.get("LLM_MODEL", "gpt-4o-mini").strip(),
            api_key=os.environ.get("LLM_API_KEY", "").strip(),
            temperature=float(os.environ.get("LLM_TEMPERATURE", "0.2") or "0.2"),
            verify_tls=os.environ.get("LLM_VERIFY_TLS", "1").strip().lower() not in {"0", "false", "no"},
        )


class LLMClient:
    """OpenAI 兼容客户端，支持流式与非流式。"""

    def __init__(self, config: Optional[LLMConfig] = None) -> None:
        self.config = config or LLMConfig.from_env()
        if OpenAI is None:
            raise RuntimeError("未安装 openai：pip install openai httpx")
        if not self.config.api_key:
            raise RuntimeError("缺少 LLM_API_KEY：请在 .env 或环境变量中设置。")
        http_client = None
        if httpx is not None and not self.config.verify_tls:
            # 兼容自签证书的自托管端点，并静默相应的告警噪音。
            try:
                import urllib3

                urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)
            except Exception:  # noqa: BLE001
                pass
            http_client = httpx.Client(verify=False, timeout=90.0)
        self.client = OpenAI(
            api_key=self.config.api_key,
            base_url=self.config.base_url,
            default_headers={"X-Api-Key": self.config.api_key},
            http_client=http_client,
        )

    def _create(self, messages, stream, with_temperature):
        """底层调用。有些网关/模型不接受自定义 temperature，
        遇到这类 400 错误时会自动退回到不带 temperature 重试一次。"""
        kwargs = {"model": self.config.model, "messages": messages, "stream": stream}
        if with_temperature:
            kwargs["temperature"] = self.config.temperature
        return self.client.chat.completions.create(**kwargs)

    def _create_tolerant(self, messages, stream):
        try:
            return self._create(messages, stream, with_temperature=True)
        except Exception as exc:  # noqa: BLE001
            # 某些模型（如仅支持默认温度的端点）会拒绝自定义 temperature。
            if "temperature" in str(exc).lower():
                return self._create(messages, stream, with_temperature=False)
            raise

    def complete(
        self,
        messages: List[Dict[str, str]],
        stream: bool = False,
        on_token: Optional[Callable[[str], None]] = None,
    ) -> str:
        if not stream:
            resp = self._create_tolerant(messages, stream=False)
            return resp.choices[0].message.content or ""

        chunks: List[str] = []
        stream_resp = self._create_tolerant(messages, stream=True)
        for chunk in stream_resp:
            if not chunk.choices:
                continue
            text = chunk.choices[0].delta.content or ""
            if text:
                chunks.append(text)
                if on_token:
                    on_token(text)
        return "".join(chunks)


class MockLLMClient:
    """会按脚本演戏的假模型。

    构造时给一串"预设回复"，每次 ``complete`` 依次吐出下一条。
    这样我们能在书里稳定复现一段多步决策，讲清楚循环怎么转，
    而不受真实模型的随机性和网络的干扰。
    """

    def __init__(self, scripted_replies: List[str]) -> None:
        self._replies = list(scripted_replies)
        self._i = 0

    def complete(
        self,
        messages: List[Dict[str, str]],
        stream: bool = False,
        on_token: Optional[Callable[[str], None]] = None,
    ) -> str:
        if self._i >= len(self._replies):
            reply = '{"action":"final","final_text":"脚本已演完。"}'
        else:
            reply = self._replies[self._i]
            self._i += 1
        if stream and on_token:
            for ch in reply:
                on_token(ch)
        return reply
