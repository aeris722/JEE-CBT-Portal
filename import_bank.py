"""Build a private bank from the supplied PDF exports, validating all joins."""

import argparse
import collections
import datetime
import hashlib
import json
import os
import re
import subprocess
from pathlib import Path

import fitz
import numpy as np
from PIL import Image

DATA = Path(__file__).parent / ".private"
SUBJECTS = ["Physics", "Chemistry", "Mathematics"]
# Practice policies. Points reconcile against the printed maxima. Negative
# marking and partial credit are practice assumptions, not supplied rules.
POLICIES = {
    300: [("single", 4, -1), ("numeric", 4, -1)],
    156: [("single", 3, -1), ("multiple", 4, -2), ("numeric", 3, 0)],
    192: [("single", 3, -1), ("multiple", 4, -2), ("single", 3, -1), ("integer", 4, 0)],
    198: [("multiple", 4, -2), ("numeric", 4, 0), ("integer", 3, -1)],
    186: [("multiple", 4, -2), ("integer", 3, 0)],
}


def policy(maximum, first):
    if maximum == 180:
        pair = [("multiple", 4, -2), ("single", 3, -1)]
        return (pair if first == 6 else pair[::-1]) + [
            ("numeric" if first == 6 else "integer", 3, 0)
        ]
    if maximum == 204:
        return (
            [("multiple", 4, -2), ("numeric", 4, 0), ("integer", 3, -1)]
            if first == 8
            else [("multiple", 4, -2), ("single", 3, -1), ("numeric", 4, 0)]
        )
    return POLICIES[maximum]


def scores(path):
    raw = (
        subprocess.check_output(["pdftotext", "-layout", path, "-"])
        .decode()
        .split("SUBJECTIVE TEST")[0]
    )
    result = {}
    for kind, chunk in re.findall(
        r"((?:MAJOR|REVIEW)_TEST)(.*?)(?=(?:MAJOR|REVIEW)_TEST|\Z)", raw, re.DOTALL
    ):
        date = re.search(r"\d\d-\d\d-\d{4}", chunk)[0]
        exam = "Main" if "J(M)" in chunk else "Advanced"
        pairs = [(int(x), int(y)) for x, y in re.findall(r"(-?\d+)\s*/\s*(\d+)", chunk)]
        assert len(pairs) == 4 and pairs[0] == tuple(map(sum, zip(*pairs[1:])))
        rank, air, _percent, percentile = re.search(
            r"/\s*\d+\s+(\d+)\s+(\d+)\s+([\d.]+)\s+([\d.]+)", chunk
        ).groups()
        result[date, exam] = {
            "score": pairs[0][0],
            "maximum": pairs[0][1],
            "subjects": [x for x, y in pairs[1:]],
            "rank": int(rank) or None,
            "air": int(air) or None,
            "percentile": float(percentile),
            "kind": kind.split("_")[0].title(),
        }
    assert len(result) == 22
    return result


def keys(text):
    result = []
    for section, qs, answers in re.findall(
        r"SECTION-([^ ]+) Q\. ([\d ]+?) A\. (.*?)(?=SECTION|CHEMISTRY|MATHEMATICS|$)",
        text,
    ):
        numbers = list(map(int, qs.split()))
        vals = answers.strip().replace(" to ", "..").replace(" or ", "|").split()
        assert len(vals) == len(numbers), (section, numbers, vals)
        result.append((section, numbers, vals))
    assert len(result) % 3 == 0 and result
    return result


ZOOM = 3


def parts(doc, start, end, solutions=False):
    """Segment the original raster only at white rows. Never render key pages."""
    current = None
    for page_no in range(start, end):
        page = doc[page_no]
        pix = page.get_pixmap(matrix=fitz.Matrix(ZOOM, ZOOM))
        im = Image.frombytes("RGB", (pix.width, pix.height), pix.samples)
        ink = np.asarray(im.convert("L")).min(axis=1) < 247
        cuts = []
        words = page.get_text("words")
        spans = [b["bbox"] for b in page.get_image_info()]
        for j, (x, y, x1, y1, t, *_) in enumerate(words):
            kind = None
            if abs(x - (72.52 if solutions else 42.52)) < 0.1 and re.fullmatch(
                r"\d{1,2}\)", t
            ):
                kind = "q"
            elif t in ["PHYSICS", "CHEMISTRY", "MATHEMATICS"] and (
                solutions or x > 190
            ):
                kind = "title"
            elif not solutions and t.startswith("SECTION-"):
                kind = "section"
            elif not solutions and t == "Common" and words[j + 1][4] == "Content":
                kind = "passage"
            if not kind:
                continue
            top = min(
                [y]
                + [
                    a
                    for left, a, right, b in spans
                    if a < y and b > y + 4 and left >= x1 - 2
                ]
            )
            cut = int(top * ZOOM)
            while cut > 0 and ink[cut - 1 : min(len(ink), cut + 2)].any():
                cut -= 1
            assert cut >= 0
            cuts.append((cut, kind, t))
        cuts.sort()
        last = 0
        for cut, kind, t in cuts + [(pix.height, "page", "")]:
            if current and current["kind"] in ["q", "passage"] and cut > last:
                active = np.where(ink[last:cut])[0]
                if len(active):
                    y0, y1 = last + active[0], last + active[-1] + 1
                    # Keep full paper width within the original left/right margins.
                    part = im.crop((0, int(y0), im.width, int(y1)))
                    current["images"].append(part)
                    if not solutions:
                        for x, y, right, bottom, word, *_ in words:
                            if (
                                abs(x - 45.12) < 0.1
                                and re.fullmatch(r"\([A-D]\)", word)
                                and last <= (y + bottom) * ZOOM / 2 < cut
                            ):
                                top = min(
                                    [y]
                                    + [
                                        a
                                        for l, a, r, b in spans
                                        if l >= right - 2 and a < y and b > y + 4
                                    ]
                                )
                                current.setdefault("choices", []).append(
                                    (
                                        word[1],
                                        len(current["images"]) - 1,
                                        round(top * ZOOM - y0),
                                        round((y + bottom) * ZOOM / 2 - y0),
                                    )
                                )
                    current["pages"].append(page_no + 1)
                    current["words"] += [
                        w[4] for w in words if last <= (w[1] + w[3]) * ZOOM / 2 < cut
                    ]
            if kind != "page":
                if current:
                    yield current
                current = {"kind": kind, "t": t, "images": [], "pages": [], "words": []}
            last = cut
    if current:
        yield current


def save_image(items, path):
    strips = [img for item in items for img in item["images"]]
    assert strips
    out = Image.new(
        "RGB",
        (max(im.width for im in strips), sum(im.height + 26 for im in strips) + 26),
        "white",
    )
    y = 26
    for im in strips:
        out.paste(im, (0, y))
        y += im.height + 26
    # Trim only horizontal margins that contain no ink.
    cols = np.where(np.asarray(out.convert("L")).min(axis=0) < 247)[0]
    out = out.crop(
        (min(94, int(cols[0])), 0, max(out.width - 94, int(cols[-1]) + 1), out.height)
    )
    out.save(path, compress_level=3)
    return [n for item in items for n in item["pages"]]


def parse(pdf, d, rec, groups, k, s, exam, date, name, output):
    code = d[0].get_text().splitlines()[0]
    rules = policy(rec["maximum"], len(groups[0][1]))
    assert len(groups) == 3 * len(rules)
    items = []
    for g, (sec, ids, values) in enumerate(groups):
        subject = SUBJECTS[g // len(rules)]
        kind, points, penalty = rules[g % len(rules)]
        for local, (n, key) in enumerate(zip(ids, values), 1):
            assert n == len(items) + 1
            if kind in ["multiple", "single"]:
                assert re.fullmatch(r"[ABCD](,[ABCD])*", key) and (
                    kind == "multiple" or len(key) == 1
                ), (code, n, kind, key)
            else:
                assert re.fullmatch(r"-?\d+(\.\d+)?((\.\.|\|)-?\d+(\.\d+)?)?", key), (
                    code,
                    n,
                    kind,
                    key,
                )
            items.append(
                {
                    "id": f"{code}-{n}",
                    "paper": code,
                    "n": n,
                    "local": local,
                    "subject": subject,
                    "section": sec,
                    "kind": kind,
                    "points": points,
                    "penalty": penalty,
                    "key": key,
                    "solution": [],
                    "issues": [],
                }
            )
    for sub in SUBJECTS:
        assert (
            sum(q["points"] for q in items if q["subject"] == sub) * 3 == rec["maximum"]
        )
    index = 0
    common = None
    section = None
    for item in parts(d, 0, k):
        if item["kind"] == "section":
            section = item["t"][8:]
            common = None
        elif item["kind"] == "passage":
            common = item
            assert re.search(r"Question No\. [13] to [24]", " ".join(common["words"]))
        elif item["kind"] == "q":
            q = items[index]
            index += 1
            assert q["local"] == int(item["t"][:-1]) and q["section"] == section, (
                q["id"],
                section,
                item["t"],
            )
            text = " ".join(item["words"])
            q["shared"] = bool(common)
            if common:
                lo, hi = map(
                    int,
                    re.search(
                        r"Question No\. (\d+) to (\d+)", " ".join(common["words"])
                    ).groups(),
                )
                assert lo <= q["local"] <= hi
            q["pages"] = save_image(
                ([common] if common else []) + [item], output / (q["id"] + ".png")
            )
            if q["kind"] in ["multiple", "single"] and not re.search(
                r"\(A\).*\(B\).*\(C\).*\(D\)", text
            ):
                q["issues"].append("option labels")
            # Estimated challenge uses only question structure, never the key.
            q["challenge"] = round(
                min(
                    1,
                    0.12
                    + len(text) / 1500
                    + sum(im.height for im in item["images"]) / 4500
                    + (
                        0.27
                        if q["kind"] == "multiple"
                        else 0.12
                        if q["kind"] != "single"
                        else 0
                    )
                    + 0.08 * bool(common),
                ),
                3,
            )
    assert index == len(items)
    previous = 0
    for item in parts(d, s, len(d), True):
        if item["kind"] != "q":
            continue
        n = int(item["t"][:-1])
        assert previous < n <= len(items)
        previous = n
        q = items[n - 1]
        q["solution"] = save_image([item], output / (q["id"] + "-s.png"))
    flags = [q["n"] for q in items if q["issues"]]
    missing = [q["n"] for q in items if not q["solution"]]
    print(
        code,
        exam,
        date,
        len(items),
        "flags",
        flags,
        "missing explanations",
        missing,
        flush=True,
    )
    return {
        "id": code,
        "name": name,
        "date": datetime.datetime.strptime(date, "%d-%m-%Y").date().isoformat(),
        "exam": exam,
        "maximum": rec["maximum"],
        "count": len(items),
        "file": pdf.name,
        "keyPages": list(range(k + 1, s + 1)),
        "flags": flags,
        "missing": missing,
        "items": items,
    }


def build(folder, trial):
    os.umask(0o077)
    output = DATA / "bank"
    output.mkdir(parents=True, exist_ok=True)
    result = scores(next(folder.rglob("*Performance Report.pdf")))
    serial = collections.Counter()
    labels = {}
    for dt in sorted(
        {dt for dt, ex in result},
        key=lambda dt: datetime.datetime.strptime(dt, "%d-%m-%Y"),
    ):
        name = result[dt, "Main"]["kind"]
        serial[name] += 1
        if name == "Review":
            name += " Test"
        labels[dt] = (
            f"{name} {8 if dt == '29-11-2026' else serial[result[dt, 'Main']['kind']]}"
        )
    papers = []
    history = {}
    seen = set()
    for pdf in sorted(folder.rglob("Solution*.pdf")):
        digest = hashlib.sha256(pdf.read_bytes()).hexdigest()
        if digest in seen:
            continue
        seen.add(digest)
        with fitz.open(pdf) as d:
            date = d[0].get_text().splitlines()[1]
            if trial and date != "26-04-2026":
                continue
            texts = [p.get_text().strip() for p in d]
            k = next(i for i, t in enumerate(texts) if t.startswith("ANSWER KEYS"))
            s = next(i for i, t in enumerate(texts) if t.startswith("SOLUTIONS"))
            groups = keys(" ".join(" ".join(texts[k:s]).split()))
            exam = (
                "Main" if [len(row[1]) for row in groups] == [20, 5] * 3 else "Advanced"
            )
            rec = result.pop((date, exam))
            paper = parse(pdf, d, rec, groups, k, s, exam, date, labels[date], output)
            papers.append(paper)
            history[paper["id"]] = rec
    assert len(papers) == (2 if trial else 22)
    papers.sort(key=lambda p: (p["date"], p["exam"]), reverse=True)
    for name, value in [("history", history), ("papers", papers)]:
        temp = DATA / (name + ".tmp")
        temp.write_text(json.dumps(value))
        temp.replace(DATA / (name + ".json"))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("folder", type=Path)
    parser.add_argument("--trial", action="store_true")
    args = parser.parse_args()
    build(args.folder, args.trial)
