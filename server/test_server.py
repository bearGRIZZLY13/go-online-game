from main import Board


def test_place_stone_on_empty_cell():
    board = Board(9)
    ok, err, captured = board.try_place_stone(0, 0, 1)
    assert ok is True
    assert board.grid[0][0] == 1


def test_capture_surrounded_stone():
    board = Board(5)
    assert board.try_place_stone(1, 1, 2)[0]
    assert board.try_place_stone(0, 1, 1)[0]
    assert board.try_place_stone(2, 1, 1)[0]
    assert board.try_place_stone(1, 0, 1)[0]
    ok, err, captured = board.try_place_stone(1, 2, 1)
    assert ok is True
    assert captured == 1
    assert board.grid[1][1] == 0


def test_suicide_is_forbidden():
    board = Board(5)
    assert board.try_place_stone(0, 1, 2)[0]
    assert board.try_place_stone(2, 1, 2)[0]
    assert board.try_place_stone(1, 0, 2)[0]
    assert board.try_place_stone(1, 2, 2)[0]
    ok, err, _ = board.try_place_stone(1, 1, 1)
    assert ok is False
    assert "Самоубийственный" in err


def test_ko_rule_rejects_repeated_position():
    board = Board(5)
    board.grid[2][0] = 2
    board.grid[2][2] = 2
    board.grid[3][1] = 2
    board.grid[2][1] = 1
    old_grid = [row[:] for row in board.grid]
    old_grid[2][1] = 0
    old_grid[1][1] = 2
    board.ko_state = tuple(tuple(row) for row in old_grid)
    ok, err, _ = board.try_place_stone(1, 1, 2)
    assert ok is False
    assert "ко" in err.lower()


def test_territory_simple():
    board = Board(3)
    board.grid[0][0] = 1
    board.grid[0][1] = 1
    board.grid[0][2] = 1
    black_territory, white_territory = board.compute_territory()
    assert black_territory == 6
    assert white_territory == 0
    