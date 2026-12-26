from pathlib import Path

import chess

from storage import FileStore, Game


def test_game_round_trip_keeps_history() -> None:
    game = Game(engine="sunfish", color=chess.BLACK, n_games=3)
    # Repeat a position twice so threefold repetition depends on history
    for san in ["Nf3", "Nf6", "Ng1", "Ng8", "Nf3", "Nf6", "Ng1", "Ng8"]:
        game.board.push_san(san)

    restored = Game.from_dict(game.to_dict())

    assert restored.board.fen() == game.board.fen()
    assert restored.board.move_stack == game.board.move_stack
    assert restored.board.can_claim_threefold_repetition()
    assert restored.engine == "sunfish"
    assert restored.color == chess.BLACK
    assert restored.n_games == 3


def test_file_store_save_and_load(tmp_path: Path) -> None:
    store = FileStore(tmp_path / "games.json")
    assert store.load(42) is None

    game = Game()
    game.board.push_san("e4")
    store.save(42, game)
    store.save(7, Game(engine="andoma"))

    loaded = store.load(42)
    assert loaded is not None
    assert loaded.board.move_stack == [chess.Move.from_uci("e2e4")]
    loaded_other = store.load(7)
    assert loaded_other is not None
    assert loaded_other.engine == "andoma"
