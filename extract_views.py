"""Produce lossless, individually addressable source images for the CBT."""

import base64
import itertools
import json
import os
import sys
from collections import Counter
from io import BytesIO
from pathlib import Path

import fitz
import numpy as np
from PIL import Image

from import_bank import DATA, parts


def frame(im):
    ink = np.asarray(im.convert("L")) < 247
    ys = np.flatnonzero(ink.any(axis=1))
    xs = np.flatnonzero(ink.any(axis=0))
    assert len(ys) and len(xs)
    return im.crop((int(xs[0]), int(ys[0]), int(xs[-1]) + 1, int(ys[-1]) + 1))


def split(q, common, item):
    with Image.open(DATA / "bank" / (q["id"] + ".png")) as src:
        original = src.convert("RGB")
    if q["kind"] not in ("single", "multiple"):
        return [frame(original)]
    anchors = item.get("choices", [])
    assert "".join(a[0] for a in anchors) == "ABCD", (q["id"], anchors)
    strips = (common["images"] if q["shared"] else []) + item["images"]
    offsets = [26]
    for strip in strips:
        offsets.append(offsets[-1] + strip.height + 26)
    assert offsets[-1] == original.height, q["id"]
    ink = np.asarray(original.convert("L")).min(axis=1) < 247
    cuts = [0]
    previous = 0
    for letter, index, top, center in anchors:
        start = offsets[len(strips) - len(item["images"]) + index]
        # Cut only in a white gutter before the label and its in-line diagrams.
        cut = max(start, start + top)
        while cut > 0 and ink[cut - 1 : cut + 2].any():
            cut -= 1
        assert previous < cut < start + center, (
            q["id"],
            letter,
            previous,
            cut,
            start + center,
        )
        previous = start + center
        cuts.append(cut)
    cuts.append(original.height)
    images = [
        frame(original.crop((0, y, original.width, end)))
        for y, end in itertools.pairwise(cuts)
    ]
    assert sum(
        np.count_nonzero(np.asarray(im.convert("L")) < 247) for im in images
    ) == np.count_nonzero(np.asarray(original.convert("L")) < 247)
    return images


def encode(image):
    buf = BytesIO()
    image.save(buf, format="PNG", compress_level=3)
    return [image.width, image.height, base64.b64encode(buf.getvalue()).decode("ascii")]


def main(folder):
    os.umask(0o077)
    target = DATA / "views"
    target.mkdir(exist_ok=True)
    pending = {p["id"]: p for p in json.loads((DATA / "papers.json").read_text())}
    totals = Counter()
    for path in sorted(folder.rglob("Solution*.pdf")):
        with fitz.open(path) as pdf:
            paper = pending.pop(pdf[0].get_text().splitlines()[0], None)
            if not paper:
                continue
            common = None
            i = 0
            for item in parts(pdf, 0, paper["keyPages"][0] - 1):
                if item["kind"] == "passage":
                    common = item
                if item["kind"] != "q":
                    continue
                q = paper["items"][i]
                assert int(item["t"][:-1]) == q["local"]
                i += 1
                dest = target / (q["id"] + ".json")
                try:
                    images = split(q, common, item)
                except AssertionError as err:
                    print("CHECK", err, flush=True)
                    totals["failed"] += 1
                    continue
                totals[len(images)] += 1
                # One private response, with an independent PNG for each control.
                temp = dest.with_suffix(".tmp")
                temp.write_text(json.dumps([encode(im) for im in images]))
                temp.replace(dest)
            assert i == paper["count"]
            print(paper["id"], totals, flush=True)
    assert not pending and not totals["failed"]


if __name__ == "__main__":
    main(Path(sys.argv[1]))
