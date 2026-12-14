"""Prints the Event Graph logic of one HUD Blueprint as T3D text.

Copy it, open the Blueprint's Event Graph in the editor and press Ctrl+V,
then compile. When a graph calls one of its own custom events (resource_pill
calls Refresh), the editor asks to "Fix Self Context Function References":
confirm, then right-click each such call and choose "Refresh Nodes".
Run outside Unreal:

  python Tools/HUD/export_graph.py resource_pill | clip        (Windows)
  python Tools/HUD/export_graph.py --list
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import widgets  # noqa: E402


def main(argv):
    if argv[1:] == ["--list"]:
        print("\n".join(widgets.BY_NAME))
        return 0
    if len(argv) != 2 or argv[1] not in widgets.BY_NAME:
        print("usage: export_graph.py <%s>" % "|".join(widgets.BY_NAME), file=sys.stderr)
        return 1
    sys.stdout.write(widgets.BY_NAME[argv[1]].graph())
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
