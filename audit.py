"""Produce answer-free audit reports without disclosing any account data."""

import argparse
import csv
import hashlib
import re
from pathlib import Path

import fitz
from PIL import Image

from app import DATA, PAPERS, read
from engine import grade, valid


def verify(folder, out):
    out.mkdir(exist_ok=True, parents=True)
    files = {}
    for pdf in folder.rglob("Solution*.pdf"):
        with fitz.open(pdf) as doc:
            code = doc[0].get_text().splitlines()[0]
        digest = hashlib.sha256(pdf.read_bytes()).hexdigest()
        if code in files:
            assert files[code][1] == digest
        files[code] = (pdf, digest)
    hist = read("history")
    index = []
    summaries = []
    for p in PAPERS:
        pdf, digest = files[p["id"]]
        with fitz.open(pdf) as doc:
            k = p["keyPages"][0] - 1
            key = " ".join(
                " ".join(doc[n - 1].get_text() for n in p["keyPages"]).split()
            )
            # Compare question anchors and options with a second pass, separate
            # from the rendered strips. The PDF numbering restarts per section.
            questions = []
            for pg in list(doc)[:k]:
                for x, y, _, _, word, *rest in pg.get_text("words"):
                    if x < 44 and re.fullmatch(r"\d{1,2}\)", word):
                        questions.append([int(word[:-1]), pg.number + 1, []])
                    elif questions:
                        questions[-1][2].append(word)
            assert len(questions) == p["count"]
            assert [
                int(n)
                for numbers in re.findall(r"Q\. ([0-9 ]+) A\.", key)
                for n in numbers.split()
            ] == list(range(1, p["count"] + 1))
            for i, (q, (local, pageno, words)) in enumerate(
                zip(p["items"], questions), 1
            ):
                assert q["n"] == i and local == q["local"] and pageno in q["pages"]
                assert all(pg <= k for pg in q["pages"]) and all(
                    pg > p["keyPages"][-1] for pg in q["solution"]
                )
                response = (
                    q["key"]
                    .replace(",", "")
                    .split("..")[0]
                    .split("|")[0]
                    .removesuffix(".00")
                )
                assert valid(q, response) and grade(q, response) == (
                    "correct",
                    q["points"],
                )
                if q["kind"] in ("multiple", "single"):
                    assert re.search(r"\(A\).*\(B\).*\(C\).*\(D\)", " ".join(words))
                for suffix in ["", "-s"] if q["solution"] else [""]:
                    with Image.open(
                        DATA / "bank" / (q["id"] + suffix + ".png")
                    ) as image:
                        assert image.width > 1200 and image.height > 55
                        image.verify()
                index.append(
                    [
                        p["id"],
                        p["file"],
                        p["exam"],
                        p["name"],
                        p["date"],
                        i,
                        q["subject"],
                        q["section"],
                        local,
                        " ".join(map(str, sorted(set(q["pages"])))),
                        q["kind"],
                        int(q["kind"] in ["multiple", "single"]) * 4,
                        "yes" if q["shared"] else "no",
                        q["points"],
                        q["penalty"],
                        " ".join(map(str, p["keyPages"])),
                        " ".join(map(str, q["solution"])) or "Missing",
                    ]
                )
            assert hist[p["id"]]["maximum"] == sum(q["points"] for q in p["items"])
            summaries.append(
                [
                    p["date"],
                    p["name"],
                    p["exam"],
                    p["count"],
                    p["maximum"],
                    p["count"] - len(p["missing"]),
                    sum(q["shared"] for q in p["items"]),
                    ", ".join(map(str, p["missing"])) or "—",
                ]
            )
    with (out / "Question-index.csv").open("w", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(
            [
                "Paper ID",
                "File",
                "Exam",
                "Test",
                "Date",
                "Key number",
                "Subject",
                "Section",
                "Printed number",
                "Question pages",
                "Type",
                "Options",
                "Shared passage",
                "Practice points",
                "Wrong mark",
                "Key pages",
                "Solution pages",
            ]
        )
        writer.writerows(index)
    text = f"""# Lakshya import audit

{len(summaries)} distinct papers · {len(index):,} questions · {sum(r[5] for r in summaries):,} numbered solution entries. The December Main duplicate was counted once.

| Date | Series | Exam | Questions | Max | Solutions | Shared stem questions | Missing solution numbers |
|---|---|---|---:|---:|---:|---:|---|
"""
    for r in summaries:
        text += "| " + " | ".join(map(str, r)) + " |\n"
    text += """
## Checks and limits

The CBT uses separate lossless images for each stem and each labelled option. Its extractor locates the actual choice labels at the PDF margin and splits only at empty rows. It compares the foreground pixel counts with the original. The review dialog keeps a copy of the combined source.

The importer renders original PDF regions at 216 dpi. A second pass checked section-local numbering against continuous keys, ordered A–D labels on choice questions, source page membership, exclusion of key pages, PNG integrity, accepted key formats and total marks. The question index records the page references, including repeated shared passages. The tests replay each supplied answer against the scoring engine. They verify mapping and arithmetic, not the mathematical correctness of the publisher’s solutions. The review was automated with visual spot checks. Some numbered explanations give only an answer.

The performance report supplies dates, categories and maxima. Series numbers follow chronological order with Review Test 8 on 29 November per the owner's instruction. Several 75-question Main papers carry a JA header. The Main identification uses the 20+5 format, date pairing and 300-mark result. No separate Paper 1/2 label or timing instructions could be confirmed.

The index lists **practice** marking assumptions. Correct points were assigned by section to reconcile the subject maxima. Main uses +4/−1, including decimal entries present in the keys. Advanced single-answer sections use +3/−1, multiple-answer sections use +4/−2 with +1 per selected correct option for a nonempty proper subset, and numerical sections use +3 or +4 with 0 or −1 for errors. Blanks are zero. Exact alternatives and inclusive ranges are read from the keys. Timing is 180 minutes full and 60 minutes subject-only. Official section penalties, partial-credit instructions, timing and disputed keys require the original instructions or corrections. No missing explanation is treated as a missing key.

## Interface reference status

I checked the [NTA Practice Centre](https://nta.ac.in/Quiz/) using the listed B.Tech mock for 9 January 2020, shift 2, ID 3991. Its general instructions specify a 180-minute server timer, timeout submission, five question states, evaluated answered review items, and navigation that only scores saved choices. The site now supports re-clicking a selected Main radio button to deselect it and collapsing the desktop palette. The official login and instructions loaded. No personal details were submitted, and the live test screen beyond the candidate declaration was not verified.

The [JEE Advanced resources](https://jeeadv.ac.in/resources.html) linked to 2026 practice tests. The provider returned an access-denied page on both. The 2027 brochure page said “Coming soon”. I checked [2026 Paper 1](https://jeeadv.ac.in/past_qps/2026_1_English.pdf) and [Paper 2](https://jeeadv.ac.in/past_qps/2026_2_English.pdf) as scoring references. Their multiple-answer partial-credit rules match the practice implementation, but their section patterns do not establish ALLEN's exact policies. The Advanced shell is an approximation. Exact mock layouts, keypad behavior and typography remain unverified for both simulators.
"""
    (out / "Import-audit.md").write_text(text)
    print(len(index), "question records", len(summaries), "papers checked")


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("folder", type=Path)
    cli.add_argument("out", type=Path)
    paths = cli.parse_args()
    verify(paths.folder, paths.out)
