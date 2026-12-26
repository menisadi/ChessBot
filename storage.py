"""Persistent per-chat game state.

Each webhook invocation starts with no memory, so a game is saved after every
handler and loaded at the start of the next one. Two backends are available:

- DynamoDB, used when the ``GAMES_TABLE`` environment variable is set (Lambda).
- A local JSON file (``games.json``), used otherwise (local polling mode).
"""

from __future__ import annotations

import json
import os
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Protocol

import chess


@dataclass
class Game:
    """One chat's game. The board is rebuilt from its start FEN and moves."""

    board: chess.Board = field(default_factory=chess.Board)
    engine: str = "random"
    count: int = 0
    pgn: str = ""
    n_games: int = 0
    color: bool = chess.WHITE
    turn: bool = chess.WHITE
    ended: bool = False

    def to_dict(self) -> dict[str, Any]:
        data = asdict(self)
        del data["board"]
        root = self.board.root()
        data["start_fen"] = root.fen()
        data["moves"] = [move.uci() for move in self.board.move_stack]
        return data

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> Game:
        board = chess.Board(data["start_fen"])
        for uci in data["moves"]:
            board.push_uci(uci)
        return cls(
            board=board,
            engine=data["engine"],
            count=int(data["count"]),
            pgn=data["pgn"],
            n_games=int(data["n_games"]),
            color=bool(data["color"]),
            turn=bool(data["turn"]),
            ended=bool(data["ended"]),
        )


class Store(Protocol):
    def load(self, cid: int) -> Game | None: ...

    def save(self, cid: int, game: Game) -> None: ...


class FileStore:
    """Keeps every chat's game in one JSON file. Meant for local use only."""

    def __init__(self, path: Path) -> None:
        self.path = path

    def _read_all(self) -> dict[str, Any]:
        if not self.path.exists():
            return {}
        return json.loads(self.path.read_text())

    def load(self, cid: int) -> Game | None:
        data = self._read_all().get(str(cid))
        return Game.from_dict(data) if data else None

    def save(self, cid: int, game: Game) -> None:
        all_games = self._read_all()
        all_games[str(cid)] = game.to_dict()
        self.path.write_text(json.dumps(all_games))


class DynamoStore:
    """Keeps each chat's game as one DynamoDB item keyed by ``chat_id``."""

    def __init__(self, table_name: str) -> None:
        import boto3

        self.table = boto3.resource("dynamodb").Table(table_name)

    def load(self, cid: int) -> Game | None:
        item = self.table.get_item(Key={"chat_id": cid}).get("Item")
        return Game.from_dict(json.loads(item["game"])) if item else None

    def save(self, cid: int, game: Game) -> None:
        self.table.put_item(
            Item={"chat_id": cid, "game": json.dumps(game.to_dict())}
        )


def make_store() -> Store:
    table_name = os.getenv("GAMES_TABLE")
    if table_name:
        return DynamoStore(table_name)
    return FileStore(Path(os.getenv("GAMES_FILE", "games.json")))
