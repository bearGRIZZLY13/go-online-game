from main import Board, GameRoom


def test_place_stone_on_empty_cell():
    """Камень успешно ставится на пустую клетку."""
    board = Board(9)
    assert board.place_stone(0, 0, 1) is True
    assert board.grid[0][0] == 1


def test_place_stone_on_occupied_cell():
    """Нельзя поставить камень на уже занятую клетку."""
    board = Board(9)
    board.place_stone(3, 3, 1)
    assert board.place_stone(3, 3, 2) is False
    assert board.grid[3][3] == 1  # Камень не перезаписался


def test_move_out_of_bounds():
    """Нельзя поставить камень за пределами доски 9x9."""
    board = Board(9)
    assert board.is_valid_move(-1, 0) is False
    assert board.is_valid_move(9, 0) is False
    assert board.is_valid_move(0, 9) is False


def test_game_room_initial_state():
    """Новая комната создаётся в ожидании игроков, первыми ходят чёрные."""
    room = GameRoom("TEST01")
    assert room.status == "waiting"
    assert room.current_turn == 1
    assert len(room.players) == 0
    