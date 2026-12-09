import os
import sys

# '.'/'S'/'E' -> '0' (open), '#' -> '1' (wall); other bytes never occur.
_TRANS = bytes.maketrans(b".#SE", b"0100")
_INVERT = bytes.maketrans(b"\x00\x01", b"\x01\x00")
_TO_ASCII = bytes.maketrans(b"\x00\x01", b"10")
_EXPAND = None


def _expand_table():
    global _EXPAND
    if _EXPAND is None:
        _EXPAND = tuple(
            bytes((b >> shift) & 1 for shift in range(7, -1, -1))
            for b in range(256)
        )
    return _EXPAND


def _coord_phase(avail, frontier, dist, width, size, target_idx):
    """Coordinate BFS seeded from a small bitset frontier.

    Returns an int answer, or (frontier_mask, avail_mask, dist) when the
    frontier grows large enough that bitset expansion is cheaper again.
    """
    # blocked[i] == 1 for walls and visited cells, 0 for unvisited open
    # cells.  avail has a 1 bit exactly on unvisited open cells, so the
    # blocked array is its bit expansion inverted.  A padding row of
    # walls on both ends makes idx +/- 1 and idx +/- width always safe
    # (the '#' separator between rows blocks horizontal wrap-around).
    table = _expand_table()
    raw = avail.to_bytes((size + 7) // 8, "big")
    core = b"".join(map(table.__getitem__, raw))[-size:].translate(_INVERT)
    pad = b"\x01" * width
    blocked = bytearray(pad + core + pad)
    target = target_idx + width

    queue = []
    mask = frontier
    while mask:
        lsb = mask & -mask
        queue.append(size - lsb.bit_length() + width)
        mask ^= lsb

    append = queue.append
    head = 0
    level_end = len(queue)
    d = dist
    while head < len(queue):
        if head == level_end:
            d += 1
            level_end = len(queue)
            if level_end - head > 64:
                # Hand back to the bitset phase.
                core = bytes(blocked[width:width + size])
                new_avail = int(core.translate(_TO_ASCII), 2)
                bits = bytearray(b"0" * size)
                for idx in queue[head:level_end]:
                    bits[idx - width] = 49  # '1'
                return int(bits, 2), new_avail, d
        idx = queue[head]
        head += 1
        nxt = idx + 1
        if not blocked[nxt]:
            if nxt == target:
                return d + 1
            blocked[nxt] = 1
            append(nxt)
        nxt = idx - 1
        if not blocked[nxt]:
            if nxt == target:
                return d + 1
            blocked[nxt] = 1
            append(nxt)
        nxt = idx + width
        if not blocked[nxt]:
            if nxt == target:
                return d + 1
            blocked[nxt] = 1
            append(nxt)
        nxt = idx - width
        if not blocked[nxt]:
            if nxt == target:
                return d + 1
            blocked[nxt] = 1
            append(nxt)
    return -1


def solve_maze(cols, rows):
    # Join rows with a '#' separator: width = cols + 1, and the separator
    # bit acts as a wall that absorbs horizontal wrap-around shifts.
    joined = b"#".join(rows)
    start = joined.find(b"S")
    goal = joined.find(b"E")
    if start < 0 or goal < 0:
        return -1
    width = cols + 1
    size = len(joined)
    walls = int(joined.translate(_TRANS), 2)
    frontier = 1 << (size - 1 - start)
    target = 1 << (size - 1 - goal)
    # avail: 1 bits on open cells not yet visited (start excluded).
    avail = ((1 << size) - 1) ^ walls ^ frontier
    dist = 0

    while True:
        # Bitset BFS: each level expands the whole frontier with a few
        # big-int shifts, independent of how many cells it contains.
        steps = 0
        while True:
            frontier = (
                (frontier << 1)
                | (frontier >> 1)
                | (frontier << width)
                | (frontier >> width)
            ) & avail
            if not frontier:
                return -1
            dist += 1
            if frontier & target:
                return dist
            avail ^= frontier
            steps += 1
            if steps == 16:
                steps = 0
                if frontier.bit_count() <= 6:
                    break
        # Long thin corridors make bitset levels wasteful (one cell per
        # level over a full-size mask); walk them cell by cell instead.
        result = _coord_phase(avail, frontier, dist, width, size, goal)
        if type(result) is int:
            return result
        frontier, avail, dist = result


def solve_batch(data):
    tokens = data.split()
    if not tokens:
        return []
    if not tokens[0][:1].isdigit():
        # Bare grid with no dimensions.
        return [solve_maze(len(tokens[0]), tokens)]
    try:
        count = int(tokens[0])
        pos = 1
        answers = []
        for _ in range(count):
            cols = int(tokens[pos + 1])
            rows_count = int(tokens[pos])
            pos += 2
            rows = tokens[pos:pos + rows_count]
            if len(rows) != rows_count:
                raise IndexError
            pos += rows_count
            answers.append(solve_maze(cols, rows))
        if pos != len(tokens):
            raise ValueError
        return answers
    except (IndexError, ValueError):
        # Single maze given as "R C" followed by R rows, with no T.
        rows_count = int(tokens[0])
        cols = int(tokens[1])
        rows = tokens[2:2 + rows_count]
        if len(rows) != rows_count:
            raise
        return [solve_maze(cols, rows)]


def main():
    input_dir = os.environ.get("MAKEFUN_INPUT_DIR", "/input")
    output_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    try:
        names = os.listdir(input_dir)
    except OSError:
        names = []
    in_files = [name for name in names if name.endswith(".in")]
    if in_files:
        os.makedirs(output_dir, exist_ok=True)
        for name in sorted(in_files):
            with open(os.path.join(input_dir, name), "rb") as handle:
                data = handle.read()
            answers = solve_batch(data)
            out_path = os.path.join(output_dir, name[:-3] + ".out")
            text = "\n".join(map(str, answers))
            if text:
                text += "\n"
            with open(out_path, "wb") as handle:
                handle.write(text.encode())
    else:
        data = sys.stdin.buffer.read()
        if data.strip():
            answers = solve_batch(data)
            sys.stdout.write("\n".join(map(str, answers)) + "\n")


if __name__ == "__main__":
    main()
