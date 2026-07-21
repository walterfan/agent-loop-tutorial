"""agentlib —— 本书配套的 Agent Loop 参考实现。

这个包把散落在各章 Notebook 里的构件收拢成可复用的模块，方便：

- 前面章节循序渐进地手写"最小版本"，把概念讲透；
- 后面章节直接 `from agentlib import ...` 引入"生产级版本"，
  避免在每个 Notebook 里重复粘贴几百行代码。

模块地图：

- ``tools``     工作区边界内的安全文件工具
- ``memory``    短期滚动记忆 + 长期落盘记忆
- ``llm``       OpenAI 兼容的大模型客户端 + Mock 客户端
- ``parsing``   把模型输出的自由文本稳健地解析成结构化 Action
- ``agent``     把以上四件事串成"思考-行动-观察-验收"的主循环

设计对应真实项目 lazy-rabbit-agent 的 ``example/agent_loop_demo.py``，
本书把它拆解、注释、逐层重建，让读者看清每一环为什么存在。
"""

from .tools import AgentTools, ToolResult
from .memory import ShortTermMemory, LongTermMemory
from .parsing import Action, extract_json_object, infer_expected_output_paths
from .llm import LLMClient, MockLLMClient, LLMConfig
from .agent import Agent
from .notebook import ensure_llm_config, load_env
from .production import (
    estimate_tokens,
    TokenBudget,
    compact_by_summary,
    ToolSpec,
    partition_tool_batches,
    TurnState,
    next_state,
)

__all__ = [
    "AgentTools",
    "ToolResult",
    "ShortTermMemory",
    "LongTermMemory",
    "Action",
    "extract_json_object",
    "infer_expected_output_paths",
    "LLMClient",
    "MockLLMClient",
    "LLMConfig",
    "Agent",
    "ensure_llm_config",
    "load_env",
    "estimate_tokens",
    "TokenBudget",
    "compact_by_summary",
    "ToolSpec",
    "partition_tool_batches",
    "TurnState",
    "next_state",
]

__version__ = "1.0.0"
