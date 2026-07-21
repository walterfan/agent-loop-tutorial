"""主循环：把工具、记忆、模型、解析串成一个能干活的 Agent。

一句话概括这个类：它就是那个"思考 → 行动 → 观察 →（验收）→ 再思考"的
while 循环，只不过每一环都换成了生产级实现：

- 思考：调真实模型，输出被强约束为一个 JSON 动作；
- 行动：按名字分发到工作区内的安全工具；
- 观察：把结果写回记忆，进入下一轮；
- 验收：模型说"我做完了"不算数——若任务要求产出文件，必须确认文件真的存在。
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional

from .llm import LLMClient, MockLLMClient
from .memory import LongTermMemory, ShortTermMemory
from .parsing import Action, extract_json_object, infer_expected_output_paths
from .tools import AgentTools

SYSTEM_PROMPT = """You are an agent running in a local workspace.
You complete the user's task by choosing tools, one step at a time.

Available tools:
1) list_dir(path)
2) read_file(path)
3) write_file(path, content)
4) append_file(path, content)
5) get_current_datetime()

Rules:
- Paths are relative to the workspace root.
- Prefer reading source before writing transformed content.
- Preserve structure (headings, lists, code blocks) for translation tasks.
- For long files: write_file the first chunk, then append_file the rest.
- Respond with STRICT JSON, exactly ONE object, no markdown fences.

If you need a tool:
{"action":"tool","tool_name":"read_file","tool_args":{"path":"input.md"}}
When done:
{"action":"final","final_text":"Done. Wrote output to ..."}
"""


class Agent:
    def __init__(
        self,
        workspace: Path,
        llm,  # LLMClient | MockLLMClient
        max_steps: int = 30,
        system_prompt: str = SYSTEM_PROMPT,
        short_memory_window: int = 20,
        enable_long_memory: bool = True,
        on_step: Optional[Callable[[int, Action, Optional[str]], None]] = None,
        verbose: bool = True,
    ) -> None:
        self.workspace = Path(workspace).resolve()
        self.tools = AgentTools(self.workspace)
        self.llm = llm
        self.max_steps = max_steps
        self.system_prompt = system_prompt
        self.short = ShortTermMemory(max_items=short_memory_window)
        self.long: Optional[LongTermMemory] = (
            LongTermMemory(self.workspace / "memory" / "long_term_memory.json")
            if enable_long_memory
            else None
        )
        self.on_step = on_step
        self.verbose = verbose
        self.messages: List[Dict[str, str]] = []

    # ---- 提示词组装：系统提示 + 记忆 + 对话历史 ----
    def _build_messages(self, task: str) -> List[Dict[str, str]]:
        recalled = ""
        if self.long is not None:
            hits = self.long.recall(task, top_k=5)
            recalled = "\n".join(
                f"- [{h.get('category','note')}] {h.get('content','')}" for h in hits
            ) or "(无)"
        msgs: List[Dict[str, str]] = [
            {"role": "system", "content": self.system_prompt},
            {"role": "system", "content": f"工作区根目录: {self.workspace}"},
            {"role": "system", "content": f"短期记忆(最近若干轮):\n{self.short.render()}"},
        ]
        if recalled:
            msgs.append({"role": "system", "content": f"长期记忆召回:\n{recalled}"})
        msgs.extend(self.messages)
        return msgs

    def _dispatch(self, name: str, args: Dict[str, Any]):
        fn = self.tools.registry().get(name)
        if fn is None:
            from .tools import ToolResult

            return ToolResult(f"未知工具: {name}", f"未知工具: {name}", ok=False)
        return fn(**args)

    def _exists(self, rel: str) -> bool:
        try:
            p = (self.workspace / rel).resolve()
            p.relative_to(self.workspace)
            return p.exists()
        except Exception:  # noqa: BLE001
            return False

    def run(self, task: str) -> str:
        """执行一个任务，返回最终结果文本。"""
        self.messages = [{"role": "user", "content": task}]
        self.short.reset()
        self.short.add("user", task)
        expected = infer_expected_output_paths(task)

        for step in range(1, self.max_steps + 1):
            raw = self.llm.complete(self._build_messages(task))

            # ① 解析：从可能脏的文本里淘出动作
            try:
                payload = extract_json_object(raw)
            except Exception:
                self.messages.append({"role": "user", "content": "上一条回复不是合法 JSON，请只返回一个 JSON 动作对象。"})
                if self.verbose:
                    print(f"[{step}] 解析失败，要求模型重发")
                continue
            action = Action.from_payload(payload)

            # ② 完成？先过验收关
            if action.kind == "final":
                missing = [p for p in expected if not self._exists(p)]
                if missing:
                    self.short.add("system", f"以下产出文件还不存在，继续干: {missing}")
                    self.messages.append(
                        {"role": "user", "content": f"别急着结束，这些文件还没生成: {missing}。请用 write_file/append_file 创建后再返回 final。"}
                    )
                    if self.on_step:
                        self.on_step(step, action, f"验收未过，缺少 {missing}")
                    if self.verbose:
                        print(f"[{step}] final 被验收拦下，缺文件: {missing}")
                    continue
                if self.long is not None:
                    self.long.add("task_result", f"task={task}; final={action.final_text}")
                if self.on_step:
                    self.on_step(step, action, None)
                if self.verbose:
                    print(f"[{step}] ✅ 完成: {action.final_text}")
                return action.final_text or "任务完成。"

            # ③ 行动：执行工具
            self.messages.append({"role": "assistant", "content": json.dumps(payload, ensure_ascii=False)})
            result = self._dispatch(action.tool_name, action.tool_args or {})
            if self.verbose:
                print(f"[{step}] {action.tool_name}({action.tool_args}) → {result.for_user}")

            # ④ 观察：结果写回记忆与对话，进入下一轮
            self.short.add("tool", f"{action.tool_name}: {result.for_llm[:800]}")
            self.messages.append({"role": "user", "content": f"工具结果 {action.tool_name}:\n{result.for_llm[:12000]}"})
            if self.long is not None and action.tool_name in {"write_file", "append_file"}:
                self.long.add("written_file", f"path={(action.tool_args or {}).get('path')}; ok={result.ok}")
            if self.on_step:
                self.on_step(step, action, result.for_user)

        return f"到达最大步数 {self.max_steps}，未完成。"
