"""工作区边界内的安全文件工具。

Agent 能读写文件是它"能干活"的前提，但也是最大的安全隐患：
一旦模型被诱导去读 ``~/.ssh/id_rsa`` 或写 ``/etc/hosts``，就是事故。
本模块的核心是 :meth:`AgentTools._safe_path`——任何路径都必须解析后
仍落在工作区内，否则直接拒绝。这一条边界检查是所有文件工具的地基。
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from pathlib import Path


@dataclass
class ToolResult:
    """工具执行结果。

    刻意区分两个视角：

    - ``for_llm``：喂回给模型的观察（可能被裁剪，避免撑爆上下文）；
    - ``for_user``：打给人看的简短摘要（终端里好读）。

    这个"双视角"设计是工程细节里很关键的一条：模型需要的和人需要的
    信息量、格式往往不同，混在一起会两头都不讨好。
    """

    for_llm: str
    for_user: str
    ok: bool = True


class AgentTools:
    """工作区边界内的文件工具集合。"""

    #: 单次读文件回传给模型的最大字符数，防止一份大文件撑爆上下文。
    FILE_MAX_LEN = 100_000

    def __init__(self, workspace: Path) -> None:
        self.workspace = Path(workspace).resolve()
        self.workspace.mkdir(parents=True, exist_ok=True)

    def _safe_path(self, raw_path: str) -> Path:
        """把相对路径解析为绝对路径，并强制它仍在工作区内。

        ``resolve()`` 会展开 ``..`` 和符号链接，所以像 ``../../etc/passwd``
        这类越界路径解析后会逃出工作区，被这里拦下。
        """
        candidate = (self.workspace / raw_path).resolve()
        # 用 os.path 语义比较前缀，避免 /work 与 /workspace 的误判。
        try:
            candidate.relative_to(self.workspace)
        except ValueError as exc:
            raise ValueError(
                f"路径越界: {raw_path!r}（工作区={self.workspace}）"
            ) from exc
        return candidate

    def list_dir(self, path: str = ".") -> ToolResult:
        try:
            target = self._safe_path(path)
            if not target.exists():
                return ToolResult(f"目录不存在: {path}", f"目录不存在 `{path}`", ok=False)
            if not target.is_dir():
                return ToolResult(f"不是目录: {path}", f"`{path}` 不是目录", ok=False)
            items = sorted(p.name + ("/" if p.is_dir() else "") for p in target.iterdir())
            preview = "\n".join(items[:200]) or "(空目录)"
            return ToolResult(
                for_llm=f"{path} 下共 {len(items)} 项：\n{preview}",
                for_user=f"列出 `{path}`（{len(items)} 项）",
            )
        except Exception as exc:  # noqa: BLE001
            return ToolResult(f"list_dir 失败: {exc}", f"列目录失败: {exc}", ok=False)

    def read_file(self, path: str) -> ToolResult:
        try:
            target = self._safe_path(path)
            if not target.is_file():
                return ToolResult(f"文件不存在: {path}", f"读不到 `{path}`", ok=False)
            content = target.read_text(encoding="utf-8")
            clipped = content[: self.FILE_MAX_LEN]
            if len(content) > len(clipped):
                clipped += f"\n... [已裁剪，剩余 {len(content) - self.FILE_MAX_LEN} 字符]"
            return ToolResult(
                for_llm=clipped,
                for_user=f"读了 `{path}`（{len(content)} 字符）",
            )
        except Exception as exc:  # noqa: BLE001
            return ToolResult(f"read_file 失败: {exc}", f"读文件失败: {exc}", ok=False)

    def write_file(self, path: str, content: str) -> ToolResult:
        try:
            target = self._safe_path(path)
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(content, encoding="utf-8")
            return ToolResult(
                for_llm=f"已写入 {len(content)} 字符到 {path}",
                for_user=f"写好了 `{path}`（{len(content)} 字符）",
            )
        except Exception as exc:  # noqa: BLE001
            return ToolResult(f"write_file 失败: {exc}", f"写文件失败: {exc}", ok=False)

    def append_file(self, path: str, content: str) -> ToolResult:
        try:
            target = self._safe_path(path)
            target.parent.mkdir(parents=True, exist_ok=True)
            prefix = "" if not target.exists() else "\n"
            existing = target.read_text(encoding="utf-8") if target.exists() else ""
            target.write_text(existing + prefix + content, encoding="utf-8")
            return ToolResult(
                for_llm=f"已追加 {len(content)} 字符到 {path}",
                for_user=f"追加到 `{path}`（{len(content)} 字符）",
            )
        except Exception as exc:  # noqa: BLE001
            return ToolResult(f"append_file 失败: {exc}", f"追加失败: {exc}", ok=False)

    def get_current_datetime(self) -> ToolResult:
        now = datetime.now().astimezone()
        human = now.strftime("%Y-%m-%d %H:%M:%S %Z%z")
        return ToolResult(
            for_llm=f"当前时间：\n- human: {human}\n- iso: {now.isoformat()}",
            for_user=f"当前时间：{human}",
        )

    # 工具注册表：名字 -> 可调用。主循环靠它做分发。
    def registry(self):
        return {
            "list_dir": self.list_dir,
            "read_file": self.read_file,
            "write_file": self.write_file,
            "append_file": self.append_file,
            "get_current_datetime": self.get_current_datetime,
        }
