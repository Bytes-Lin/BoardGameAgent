"""内置游戏的组合入口。平台只按游戏 ID 取得知识包与受信任的适配器工厂。"""

from collections.abc import Callable
from dataclasses import dataclass

from .avalon import AvalonAdapter, validate_boards
from .config import PROJECT_ROOT
from .engine import Data, GameEngine, require
from .packages import GamePackage, load_builtin
from .werewolf import WerewolfAdapter


@dataclass(frozen=True)
class Registration:
    package: GamePackage
    factory: Callable[[GamePackage, str, list[str]], GameEngine]

    def create(self, board: str, players: list[str]) -> GameEngine:
        return self.factory(self.package, board, players)

    def listing(self) -> Data:
        manifest = self.package.manifest
        return {
            "id": manifest["id"],
            "name": manifest["name"],
            "version": manifest["version"],
            "default_board": manifest["default_board"],
            "capabilities": manifest["capabilities"],
            "boards": self.package.definition["boards"],
            "roles": self.package.definition["roles"],
            "documents": list(manifest["documents"]),
        }


werewolf = load_builtin(PROJECT_ROOT / "games" / "werewolf")
require(
    set(werewolf.definition["boards"]) == {f"ww_{n}" for n in range(6, 13)}
    and all(
        werewolf.definition["boards"][f"ww_{n}"]["player_count"] == n
        for n in range(6, 13)
    )
    and set(werewolf.definition["roles"])
    == {"werewolf", "seer", "guard", "witch", "hunter", "villager"},
    "狼人杀版型或角色契约不完整",
)
avalon = load_builtin(PROJECT_ROOT / "games" / "avalon")
validate_boards(avalon)
REGISTRY = {
    "werewolf": Registration(werewolf, WerewolfAdapter),
    "avalon": Registration(avalon, AvalonAdapter),
}
