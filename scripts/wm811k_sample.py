"""Non-executing extraction for the pinned Kaggle WM-811K v1 archive only.

We only inspect literal opcodes with pickletools. Never deserialize a remote pickle.
The file hash pins the column offsets, shape conventions, dtypes and row order.
"""
import csv
import hashlib
from pathlib import Path
import pickletools
import struct
import sys

import numpy as np

EXPECTED = "1d04fccb3dd3176b276878b926b20fead7e077c5751e4d353ea9741a5e7b5c65"
ROWS = 811457
SAMPLES = {0: "none", 44: "Center", 100: "Edge-Ring", 134: "Scratch"}
STATUS = ["INACTIVE", "PASS", "FAIL"]


def strings(stream, offset):
    stream.seek(offset)
    out = []
    for op, arg, _ in pickletools.genops(stream):
        if op.name == "SHORT_BINSTRING" and (not arg or len(arg) >= 12):
            out.append(arg.encode("latin1").decode("utf-32le"))
            if len(out) > max(SAMPLES):
                return out
    raise ValueError("Missing metadata")


def maps(stream):
    stream.seek(12983935)
    shape, i = [], 0
    for op, arg, _ in pickletools.genops(stream):
        if op.name == "MARK":
            shape = []
        elif op.name in ("BININT1", "BININT2", "BININT"):
            shape.append(arg)
        elif op.name == "TUPLE2" and len(shape) == 3:
            dims = shape[1:]
        elif op.name in ("NEWTRUE", "NEWFALSE"):
            order = "F" if op.name == "NEWTRUE" else "C"
        elif op.name == "BINSTRING":
            if i in SAMPLES:
                yield i, np.frombuffer(arg.encode("latin1"), dtype=np.uint8).reshape(dims, order=order)
            if i == max(SAMPLES):
                return
            i += 1


def extract(stream):
    if hashlib.file_digest(stream, "sha256").hexdigest() != EXPECTED:
        raise ValueError("Only the pinned original LSWMD.pkl is supported")
    lots = strings(stream, 1957680457)
    labels = strings(stream, 2058997216)
    stream.seek(589)
    sizes = struct.unpack("<135d", stream.read(135 * 8))
    stream.seek(589 + ROWS * 8)
    indices = struct.unpack("<135d", stream.read(135 * 8))
    rows = []
    seen = set()
    for i, grid in maps(stream):
        if labels[i] != SAMPLES[i] or np.count_nonzero(grid) != sizes[i] or grid.max() > 2:
            raise ValueError(f"Unexpected label or die count at row {i}")
        seen.add(i)
        key = f"{lots[i]}-W{int(indices[i])}"
        for (row, col), value in np.ndenumerate(grid):
            rows.append([key, col, grid.shape[0]-1-row, STATUS[value], lots[i], int(indices[i]), labels[i], i])
        print(i, key, labels[i], grid.shape, np.bincount(grid.flatten()).tolist())
    if seen != SAMPLES.keys():
        raise ValueError("Unexpected sample indices")
    return rows


if __name__ == "__main__":
    with Path(sys.argv[1]).open("rb") as source:
        rows = extract(source)
    with Path(sys.argv[2]).open("w", encoding="utf-8", newline="") as target:
        writer = csv.writer(target, lineterminator="\n")
        writer.writerow(["wafer_id", "die_x", "die_y", "status", "lotName", "waferIndex", "failureType", "sourceIndex"])
        writer.writerows(rows)
