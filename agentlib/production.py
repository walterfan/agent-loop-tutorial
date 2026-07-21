"""生产级模式的最小可跑实现。

本模块把真实框架（如 nanobot）里几个"超出玩具范围"的模式，抽成最小、
可运行、可讲解的版本，供《从玩具到生产》一章现场演示：

- :func:`estimate_tokens` / :class:`TokenBudget`
    以 **token 预算**（而非消息条数）决定何时压缩上下文。
- :func:`partition_tool_batches`
    把连续的"只读安全"工具分到同一批并发执行，遇到"有副作用"的工具就切批串行。
- :class:`TurnState` / :func:`next_state`
    用**显式状态机**表达一轮对话，而不是一个大 while 循环。

这些都是教学用的精简版；真实实现要处理更多边界，但内核思路一致。
参考：nanobot 的 agent/memory.py、agent/runner.py、agent/loop.py。
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum, auto
from typing import Callable, Dict, List, Tuple


# --------------------------------------------------------------------------
# 1) Token 预算：按预算而非条数来压缩
# --------------------------------------------------------------------------
def estimate_tokens(text: str) -> int:
    """极粗略的 token 估算：约 4 个字符 ~ 1 token（英文），中文更接近 1.5 字符/token。

    真实项目会用模型自带的分词器精确计数；这里够把"预算"概念讲清楚。
    """
    if not text:
        return 0
    # 混合估算：ASCII 段按 4 字符/token，非 ASCII（中日韩）按 1.7 字符/token
    ascii_chars = sum(1 for c in text if ord(c) < 128)
    other = len(text) - ascii_chars
    return int(ascii_chars / 4 + other / 1.7) + 1


@dataclass
class TokenBudget:
    """上下文 token 预算。

    预算 = 上下文窗口 - 生成保留 - 安全余量。当"已用" > 预算时，就该压缩了。
    这正是 nanobot 触发上下文合并的判据（memory.py 的 `_input_token_budget`）。
    """

    context_window: int = 8192
    reserve_for_completion: int = 1024
    safety_buffer: int = 512

    @property
    def input_budget(self) -> int:
        return max(0, self.context_window - self.reserve_for_completion - self.safety_buffer)

    def used(self, messages: List[Dict[str, str]]) -> int:
        return sum(estimate_tokens(m.get("content", "")) for m in messages)

    def over_budget(self, messages: List[Dict[str, str]]) -> bool:
        return self.used(messages) > self.input_budget


def compact_by_summary(
    messages: List[Dict[str, str]],
    budget: TokenBudget,
    summarize: Callable[[List[Dict[str, str]]], str],
    keep_recent: int = 2,
) -> List[Dict[str, str]]:
    """当超预算时，把较早的消息交给 `summarize` 压成一条摘要，保留最近 `keep_recent` 条。

    关键点（对齐 nanobot）：
    - 触发条件是**超预算**，不是"消息条数到 N"；
    - 在**用户轮边界**切分更稳妥（这里简化为按条数保留最近若干条）；
    - 摘要失败时应退回"截断保留原文"，绝不丢数据（此处交由调用方的 summarize 决定）。
    """
    if not budget.over_budget(messages) or len(messages) <= keep_recent + 1:
        return messages
    head, tail = messages[:-keep_recent], messages[-keep_recent:]
    summary_text = summarize(head)
    summary_msg = {"role": "system", "content": f"[早期对话摘要] {summary_text}"}
    return [summary_msg] + tail


# --------------------------------------------------------------------------
# 2) 并发工具批：只读安全的工具并行跑，有副作用的切批串行
# --------------------------------------------------------------------------
@dataclass
class ToolSpec:
    """工具的并发属性。read_only 且非 exclusive 的工具可与同类并发。"""

    name: str
    read_only: bool = False
    exclusive: bool = False

    @property
    def concurrency_safe(self) -> bool:
        return self.read_only and not self.exclusive


def partition_tool_batches(calls: List[ToolSpec]) -> List[List[ToolSpec]]:
    """把一串工具调用切成若干"批"：

    - 连续的并发安全工具归入同一批（可 asyncio.gather 并行）；
    - 遇到非并发安全的工具，单独成批，形成串行边界。

    对齐 nanobot 的 `_partition_tool_batches`。例如
    [read, read, write, read] -> [[read, read], [write], [read]]。
    """
    batches: List[List[ToolSpec]] = []
    current: List[ToolSpec] = []
    for c in calls:
        if c.concurrency_safe:
            current.append(c)
        else:
            if current:
                batches.append(current)
                current = []
            batches.append([c])  # 有副作用的工具单独成批
    if current:
        batches.append(current)
    return batches


# --------------------------------------------------------------------------
# 3) 显式状态机：一轮对话不是一个大 while，而是有名字的状态迁移
# --------------------------------------------------------------------------
class TurnState(Enum):
    RESTORE = auto()   # 恢复历史/会话
    COMPACT = auto()   # 按预算压缩上下文
    BUILD = auto()     # 组装提示词
    RUN = auto()       # 思考-行动-观察内循环
    ACCEPT = auto()    # 验收产出
    SAVE = auto()      # 落盘记忆/会话
    RESPOND = auto()   # 回复用户
    DONE = auto()


# 迁移表：把"下一步去哪"从代码里抽成数据，一眼看清整轮流程
_TRANSITIONS: Dict[Tuple[TurnState, str], TurnState] = {
    (TurnState.RESTORE, "ok"): TurnState.COMPACT,
    (TurnState.COMPACT, "ok"): TurnState.BUILD,
    (TurnState.BUILD, "ok"): TurnState.RUN,
    (TurnState.RUN, "ok"): TurnState.ACCEPT,
    (TurnState.ACCEPT, "pass"): TurnState.SAVE,
    (TurnState.ACCEPT, "reject"): TurnState.RUN,   # 验收不过，打回继续干
    (TurnState.SAVE, "ok"): TurnState.RESPOND,
    (TurnState.RESPOND, "ok"): TurnState.DONE,
}


def next_state(state: TurnState, event: str) -> TurnState:
    """按迁移表决定下一个状态；没有对应迁移就是 bug，直接报错（对齐 nanobot 的严格校验）。"""
    nxt = _TRANSITIONS.get((state, event))
    if nxt is None:
        raise RuntimeError(f"非法状态迁移：从 {state.name} 收到事件 {event!r}")
    return nxt
