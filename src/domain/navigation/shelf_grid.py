"""Where the cursor goes within a library shelf laid out as a grid."""

from kasual_kit.navigation import Event


def grid_step(index: int, count: int, columns: int, event: str) -> int | None:
    row, column = divmod(index, columns)
    last_row = (count - 1) // columns
    if event == Event.LEFT:
        return index - 1 if column > 0 else index
    if event == Event.RIGHT:
        return index + 1 if column < columns - 1 and index + 1 < count else index
    if event == Event.UP:
        return index - columns if row > 0 else None
    if event == Event.DOWN:
        return min(index + columns, count - 1) if row < last_row else None
    return index
