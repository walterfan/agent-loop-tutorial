"""把模型的自由文本，稳健地解析成结构化的 Action。

这是 Agent 工程里最脏也最重要的一块：大模型嘴上答应"只吐一个 JSON"，
实际经常给你套上 ```json 代码围栏、在前面写一段废话、或者一口气吐两个对象。
本模块提供：

- :class:`Action`：结构化的动作（调用工具，或宣布完成）；
- :func:`extract_json_object`：从脏文本里"淘"出第一个像动作的 JSON；
- :func:`infer_expected_output_paths`：从自然语言任务里猜出应产出的文件，
  为后面的"验收关"提供依据。
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from typing import Any, Dict, List, Optional


@dataclass
class Action:
    """一次决策的结构化结果。"""

    kind: str  # "tool" | "final"
    tool_name: Optional[str] = None
    tool_args: Optional[Dict[str, Any]] = None
    final_text: Optional[str] = None

    @classmethod
    def from_payload(cls, payload: Dict[str, Any]) -> "Action":
        action = str(payload.get("action", "")).strip().lower()
        if action == "final":
            return cls(kind="final", final_text=str(payload.get("final_text", "任务完成。")))
        if action == "tool":
            args = payload.get("tool_args", {})
            if not isinstance(args, dict):
                args = {}
            return cls(kind="tool", tool_name=str(payload.get("tool_name", "")).strip(), tool_args=args)
        # 兜底：格式不对就安全停机，而不是崩溃。
        return cls(kind="final", final_text="模型返回了非法动作格式，已安全停止。")


def extract_json_object(raw: str) -> Dict[str, Any]:
    """从可能夹带杂质的文本里提取第一个"动作 JSON"。

    处理三种常见脏情况：代码围栏、前后废话、多个 JSON 对象拼在一起。
    """
    text = raw.strip()

    # 1) 去掉 ```json ... ``` 围栏
    if text.startswith("```"):
        text = re.sub(r"^```(?:json)?\s*", "", text, flags=re.IGNORECASE)
        text = re.sub(r"\s*```$", "", text).strip()

    # 2) 快路径：整段就是一个 JSON 对象
    try:
        parsed = json.loads(text)
        if isinstance(parsed, dict):
            return parsed
    except json.JSONDecodeError:
        pass

    # 3) 稳健路径：扫描所有 { 起点，找第一个含 "action" 字段的对象
    decoder = json.JSONDecoder()
    idx = 0
    while idx < len(text):
        while idx < len(text) and text[idx] != "{":
            idx += 1
        if idx >= len(text):
            break
        try:
            obj, next_idx = decoder.raw_decode(text, idx)
            if isinstance(obj, dict) and "action" in obj:
                return obj
            idx = max(next_idx, idx + 1)
        except json.JSONDecodeError:
            idx += 1

    raise json.JSONDecodeError("没找到合法的动作 JSON", text, 0)


def infer_expected_output_paths(task: str) -> List[str]:
    """从自然语言任务里，猜出"应该产出哪些文件"。

    例如 "translate input_en.md to output_zh.md" 会猜出 ``output_zh.md``。
    这些猜测用于验收关：模型说"我做完了"时，先确认这些文件真的存在。
    """
    patterns = [
        r"\binto\s+([^\s,;]+)",
        r"\bto\s+([^\s,;]+)",
        r"\bsave\s+(?:it\s+)?to\s+([^\s,;]+)",
        r"\bwrite\s+(?:it\s+)?to\s+([^\s,;]+)",
        r"\boutput\s+to\s+([^\s,;]+)",
        r"保存到\s*([^\s,;，；]+)",
        r"写到\s*([^\s,;，；]+)",
    ]
    hits: List[str] = []
    for pat in patterns:
        for match in re.findall(pat, task, flags=re.IGNORECASE):
            candidate = str(match).strip().strip("`'\"")
            if candidate.endswith((".", "，", "。")):
                candidate = candidate[:-1]
            if "/" in candidate or "." in candidate:
                hits.append(candidate)
    seen, out = set(), []
    for item in hits:
        if item not in seen:
            seen.add(item)
            out.append(item)
    return out
