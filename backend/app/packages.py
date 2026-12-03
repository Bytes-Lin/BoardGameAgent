"""可信内置包注册与版本绑定，只能按注册文档 ID 读取当前游戏知识。"""

from dataclasses import dataclass
from pathlib import Path

import yaml  # type: ignore[import-untyped]

from .engine import Data, require


@dataclass
class GamePackage:
    manifest: Data
    definition: Data
    documents: dict[str, str]

    def read(self, document: str) -> str:
        require(document in self.documents, "规则章节不存在")
        return self.documents[document]


def load_builtin(root: Path) -> GamePackage:
    """启动时核对版本、座位总数与支持的角色；游戏期间使用这一份配置。"""
    manifest = yaml.safe_load((root / "manifest.yaml").read_text("utf-8"))
    definition = yaml.safe_load((root / "definition.yaml").read_text("utf-8"))
    require(
        manifest["id"] == definition["game_id"]
        and manifest["version"] == definition["version"],
        "游戏包版本不一致",
    )
    boards = definition["boards"]
    require(
        manifest["default_board"] in boards
        # 同一人数可以有多个固定版型，只要求实际覆盖的人数与声明一致。
        and {b["player_count"] for b in boards.values()}
        == set(manifest["supported_player_counts"]),
        "版型不完整",
    )
    roles = set(definition["roles"])
    for board in boards.values():
        counts = board["role_counts"]
        require(
            set(counts) <= roles
            and all(isinstance(n, int) and n > 0 for n in counts.values())
            and sum(counts.values()) == board["player_count"],
            "版型配置无效",
        )
    paths = {
        **manifest["documents"],
        **manifest["agent_guidance"],
        "index": manifest["skill_entry"],
    }
    documents = {}
    for name, relative in paths.items():
        path = (root / relative).resolve()
        require(path.is_relative_to((root / "skills").resolve()), "规则文档路径无效")
        documents[name] = path.read_text("utf-8")
    return GamePackage(manifest, definition, documents)
