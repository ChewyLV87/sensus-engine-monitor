#!/usr/bin/env python3
"""Create a separate PC simulator copy with Bluetooth-rejection stand-ins.

Never patches the application, installed firmware or the original simulator.
No Bluetooth or network hardware is accessed by the added stand-ins.
"""
import argparse
import ast
from pathlib import Path

PATCHES = (
    (
        "    def GetProcAddressW(self, mod, name, *_):\n",
        "    # Simulator-only: fake module handles do not map to real DLLs.\n"
        "    def FreeLibrary(self, mod, *_): return int(mod in self.mods)\n\n"
        "    def GetProcAddressW(self, mod, name, *_):\n",
    ),
    (
        "    def n_WSAStartup(self, *_): return 0\n",
        "    def n_WSAStartup(self, *_): return 0\n"
        "    def n_WSACleanup(self, *_): return 0\n",
    ),
    (
        "    def n_socket(self, *_):\n",
        "    def n_socket(self, *args):\n"
        "        # The PC simulator does NOT emulate AF_BTH/RFCOMM.\n"
        "        # Never turn this probe into an ordinary TCP socket.\n"
        "        if args and args[0] == 32: return self.fail(10047)\n",
    ),
)

def patch(source):
    tree = ast.parse(source)
    tile = next((n for n in tree.body if isinstance(n, ast.ClassDef)
                 and n.name == "TileSim"), None)
    if tile is None:
        raise ValueError("Unexpected simulator: TileSim not found")
    methods = {n.name for n in tile.body if isinstance(n, ast.FunctionDef)}
    if "FreeLibrary" in methods or "n_WSACleanup" in methods:
        raise ValueError("This simulator version differs; inspect it before patching.")
    for old, new in PATCHES:
        if source.count(old) != 1:
            raise ValueError("Expected simulator anchor not unique: " + old.strip())
        source = source.replace(old, new, 1)
    ast.parse(source)
    return source

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("simulator", type=Path)
    args = parser.parse_args()
    original = args.simulator.resolve(strict=True)
    target = original.with_name("ihu-tile-sim-bt-test.py")
    source = patch(original.read_text(encoding="utf-8"))
    if target.exists():
        if target.read_text(encoding="utf-8") != source:
            parser.error("Existing test simulator differs; refusing to overwrite it.")
    else:
        with target.open("x", encoding="utf-8") as file:
            file.write(source)
    print(target)

if __name__ == "__main__":
    main()
