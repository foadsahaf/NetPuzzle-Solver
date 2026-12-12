# -*- coding: utf-8 -*-
"""
solve_runner.py - runs ONE search algorithm in its own process for the GUI.

Why a separate process?
  - the GUI stays responsive while BFS/DFS/A* work (up to 30 s),
  - the STOP button can really kill a search (the algorithms have no cancel hook),
  - tracemalloc (memory measurement) does not slow the GUI down.

Protocol (used by gui.py):
  stdin : JSON {"algo": "BFS"|"DFS"|"A*", "width", "height", "tiles": [[mask,...],...],
                "max_seconds", "max_nodes"}
  stdout: JSON {"status", "moves": [[r, c, k], ...], "time_ms", "expanded", "kept",
                "peak_bytes"}
"""

import json
import sys
import tracemalloc

from algorithms import astar, bfs, dfs

SOLVERS = {
    "BFS": bfs.solve,
    "DFS": dfs.solve,
    "A*": astar.solve,
}


def main():
    data = json.load(sys.stdin)

    puzzle = {
        "width": data["width"],
        "height": data["height"],
        "tiles": data["tiles"],
        "seed": "",
        "name": "gui",
    }

    solve = SOLVERS[data["algo"]]

    tracemalloc.start()
    result = solve(puzzle, data.get("max_seconds"), data.get("max_nodes"))
    _current, peak = tracemalloc.get_traced_memory()
    tracemalloc.stop()

    out = dict(result)
    out["moves"] = [list(m) for m in result["moves"]]
    out["peak_bytes"] = peak

    sys.stdout.write(json.dumps(out))
    sys.stdout.flush()


if __name__ == "__main__":
    main()
