"""Agent 的记忆：短期滚动窗口 + 长期落盘召回。

- **短期记忆**解决"上下文别爆炸"：只留最近 N 条，老的自然滑出窗口。
- **长期记忆**解决"跨会话别失忆"：落盘成 JSON，用简单的词项打分召回。

真实系统里长期记忆通常升级为向量数据库 + 语义检索，但原理不变：
先存，再按相关度召回一小撮塞回提示词。这里用最朴素的实现把思路讲清楚。
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Dict, List


class ShortTermMemory:
    """带上限的滚动窗口，只保留最近若干条对话/观察。"""

    def __init__(self, max_items: int = 20, per_item_chars: int = 4000) -> None:
        self.max_items = max(1, max_items)
        self.per_item_chars = per_item_chars
        self.items: List[Dict[str, str]] = []

    def reset(self) -> None:
        self.items = []

    def add(self, role: str, content: str) -> None:
        self.items.append({"role": role, "content": content[: self.per_item_chars]})
        # 关键一行：越界即裁剪，永远只留最近 max_items 条。
        self.items = self.items[-self.max_items :]

    def render(self) -> str:
        if not self.items:
            return "(空)"
        return "\n".join(
            f"{i}. [{x['role']}] {x['content']}" for i, x in enumerate(self.items, 1)
        )


class LongTermMemory:
    """落盘的长期记忆，跨会话可召回。

    存储格式是一个 JSON 数组，每条 ``{"category", "content"}``。
    召回用最朴素的"词项命中计数"打分——够把概念讲清楚，
    真实项目可无缝替换成向量检索。
    """

    def __init__(self, file_path: Path, max_items: int = 200) -> None:
        self.file_path = Path(file_path)
        self.max_items = max(10, max_items)
        self.items: List[Dict[str, str]] = []
        self._load()

    def _load(self) -> None:
        try:
            if self.file_path.exists():
                raw = json.loads(self.file_path.read_text(encoding="utf-8"))
                if isinstance(raw, list):
                    self.items = [x for x in raw if isinstance(x, dict)][-self.max_items :]
        except Exception:  # noqa: BLE001
            self.items = []

    def _save(self) -> None:
        self.file_path.parent.mkdir(parents=True, exist_ok=True)
        self.file_path.write_text(
            json.dumps(self.items[-self.max_items :], ensure_ascii=False, indent=2),
            encoding="utf-8",
        )

    def add(self, category: str, content: str) -> None:
        self.items.append({"category": category, "content": content.strip()[:1000]})
        self.items = self.items[-self.max_items :]
        self._save()

    def recall(self, query: str, top_k: int = 5) -> List[Dict[str, str]]:
        """按关键词命中数打分，返回最相关的 top_k 条。"""
        q_terms = set(re.findall(r"[a-zA-Z0-9_\-\u4e00-\u9fff]+", query.lower()))
        if not q_terms:
            return self.items[-top_k:]
        scored = []
        for item in self.items:
            content = item.get("content", "").lower()
            score = sum(1 for t in q_terms if t in content)
            if score > 0:
                scored.append((score, item))
        scored.sort(key=lambda x: x[0], reverse=True)
        return [x[1] for x in scored[:top_k]] or self.items[-top_k:]
