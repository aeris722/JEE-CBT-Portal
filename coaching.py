"""Compute the evidence Gemini may cite. Keep scores and question links server-owned."""

import json
from collections import Counter
from statistics import mean, median

from engine import SUBJECTS

COMMON = """You are a JEE tutor reviewing one student's performance. Speak directly to the student.
Identify the most consequential pattern, then explain why it matters for the next attempt.
Use only the supplied evidence. Pick one to three distinct evidence IDs, strongest first.
Each finding will show the exact statistic beside your interpretation. Interpret it instead of
copying it. Cross-check apparent weaknesses against a strength or contrary signal when possible.
Distinguish observations from hypotheses. Never infer chapters, question content, motivation,
carelessness, paper difficulty or future ranks. Never present a hypothetical gain as guaranteed.
When evidence is sparse or all responses are blank, acknowledge it and propose a diagnostic.
Give one practical experiment tied to the leading finding and one measurable way to evaluate it.
No calendar, daily routine, generic tips, motivational filler, markdown or invented numbers.
Use a concise standalone headline and short plain sentences. Stay under 220 words total.
"""

HISTORY = (
    COMMON
    + """
Review one exam type. Historical rows are chronological [total, maximum, physics, chemistry,
mathematics, percentile]. Subject maxima are one third of the paper total. Compare percentages
when maxima vary. Look for which subject drove the shift, consistency vs isolated outliers,
and whether percentile and score move together. Percentile is relative standing, not percent marks.
Original scores and later practice are separate samples. Practice counts can include retakes.
Do not attribute historical score changes to the timing or mistakes observed in later drills.
"""
)

ATTEMPT = (
    COMMON
    + """
Explain this attempt. Items are [question number, subject, format, result, marks, active seconds,
visits, net marks changed since first visit, possible marks]. Time values measure activity,
not effort. Separate penalties from unearned marks, skips from wrong answers, and partial credit
from full errors. Exclude ungraded items. Consider costly decisions, revisits, and strengths
worth repeating. Cite question evidence when relevant. A long visit alone does not prove an error.
Compare to the same paper only where a comparable score is supplied. Never compare a short
custom set or one subject directly with a full exam. Keep proposed thresholds clearly hypothetical.
"""
)


def add(facts, label, detail, **extra):
    facts[f"F{len(facts) + 1}"] = {"label": label, "detail": detail, **extra}


def trend(facts, label, values, percentile=False):
    if not values:
        return
    unit = "" if percentile else "%"
    if len(values) == 1:
        add(facts, label, f"One paper · {values[0]:.1f}{unit}")
        return
    n = min(3, len(values) // 2)
    first, last = mean(values[:n]), mean(values[-n:])
    change = "percentile points" if percentile else "percentage points"
    add(
        facts,
        label,
        f"First {n} vs latest {n} · {first:.1f}{unit} → {last:.1f}{unit} ({last - first:+.1f} {change})"
        f" · Range across {len(values)} papers: {min(values):.1f}–{max(values):.1f}{unit}",
    )


def history_facts(learner, attempts, exam):
    facts = {}
    rows = learner["historical_rows_total_max_P_C_M_percentile"]
    if rows:
        latest = rows[-1]
        add(
            facts,
            "Latest original paper",
            f"{latest[0]}/{latest[1]} marks · {latest[-1]:.2f} percentile",
        )
        trend(facts, "Original scores", [100 * r[0] / r[1] for r in rows])
        trend(facts, "Percentile", [r[5] for r in rows], True)
    for i, subject in enumerate(SUBJECTS):
        trend(
            facts, subject + " · original scores", [300 * r[2 + i] / r[1] for r in rows]
        )
        stats = learner["subjects"][subject]
        counts = Counter(stats["practice"])
        answered = sum(counts[k] for k in ("correct", "partial", "wrong"))
        if answered or counts["blank"]:
            add(
                facts,
                subject + " · practice",
                f"{counts['correct']} fully correct of {answered} attempted · {counts['partial']} partial · "
                f"{counts['wrong']} wrong · {counts['blank']} blank · {stats['lost_to_negatives']} marks lost to penalties",
            )
    full = sorted(
        (
            a
            for a in attempts
            if a["exam"] == exam
            and a["mode"] == "Full"
            and a.get("report", {}).get("maximum")
        ),
        key=lambda a: a["finish"],
    )
    trend(
        facts,
        "Full practice scores",
        [100 * a["report"]["score"] / a["report"]["maximum"] for a in full],
    )
    return facts


def attempt_facts(attempt, bank, original, earlier):
    report = attempt["report"]
    facts = {}
    rows = [
        (i, r, bank[r["id"]])
        for i, r in enumerate(report["rows"], 1)
        if r["status"] != "ungraded"
    ]
    add(
        facts,
        "Graded score",
        f"{report['score']}/{report['maximum']} marks · {len(rows)} graded questions"
        if rows
        else "No graded questions",
    )
    if original and attempt["mode"] in ("Full", "Subject"):
        full = attempt["mode"] == "Full"
        score = (
            original["score"]
            if full
            else original["subjects"][SUBJECTS.index(attempt["subject"])]
        )
        maximum = original["maximum"] if full else original["maximum"] // 3
        if maximum == report["maximum"]:
            add(
                facts,
                "Same paper · original vs now",
                f"{score}/{maximum} → {report['score']}/{maximum} marks",
            )
    if attempt["paper"]:
        prev = [
            a
            for a in earlier
            if a["paper"] == attempt["paper"]
            and a["subject"] == attempt["subject"]
            and a["mode"] == attempt["mode"]
            and a["report"]["maximum"] == report["maximum"]
        ]
        if prev:
            prior = max(prev, key=lambda a: a["finish"])["report"]["score"]
            add(
                facts,
                "Previous attempt on this paper",
                f"{prior} → {report['score']} marks out of {report['maximum']}",
            )
    for subject in SUBJECTS:
        group = [(r, q) for _, r, q in rows if q["subject"] == subject]
        if not group:
            continue
        counts = Counter(r["status"] for r, q in group)
        points = sum(r["marks"] for r, q in group)
        maximum = sum(q["points"] for r, q in group)
        penalty = sum(max(0, -r["marks"]) for r, q in group)
        add(
            facts,
            subject,
            f"{points}/{maximum} marks · {counts['correct']} correct · {counts['partial']} partial · "
            f"{counts['wrong']} wrong · {counts['blank']} blank · {penalty} marks lost to penalties",
        )
        spent = [r["seconds"] for r, q in group if r["seconds"] > 0]
        if spent:
            missed = sum(
                r["seconds"] for r, q in group if r["status"] in ("wrong", "blank")
            )
            add(
                facts,
                subject + " · active time",
                f"{sum(spent):.0f}s total · {median(spent):.0f}s median for timed questions · {missed:.0f}s on wrong or blank answers",
            )
    revisits = [r for _, r, q in rows if len(r["orders"]) > 1]
    if revisits:
        add(
            facts,
            "Revisits",
            f"{len(revisits)} revisited · {sum(r['delta'] > 0 for r in revisits)} improved · "
            f"{sum(r['delta'] < 0 for r in revisits)} declined · {sum(r['delta'] for r in revisits):+} marks net",
        )
    misses = [
        item
        for item in rows
        if item[1]["status"] != "correct"
        and (item[1]["orders"] or item[1]["status"] != "blank")
    ]
    for i, r, q in sorted(misses, key=lambda t: t[1]["seconds"], reverse=True)[:4]:
        add(
            facts,
            f"Q{i} · {q['subject']} · {q['kind']}",
            f"{r['status'].capitalize()} · {r['marks']}/{q['points']} marks · {r['seconds']:.0f}s · {len(r['orders'])} visits",
            question=i,
        )
    return facts


def schema(facts):
    text = {"type": "STRING"}
    return {
        "type": "OBJECT",
        "required": ["headline", "findings", "experiment", "measure"],
        "properties": {
            "headline": {
                **text,
                "description": "The main conclusion in a short sentence.",
            },
            "findings": {
                "type": "ARRAY",
                "minItems": 1,
                "maxItems": min(3, len(facts)),
                "items": {
                    "type": "OBJECT",
                    "required": ["evidence", "interpretation"],
                    "properties": {
                        "evidence": {"type": "STRING", "enum": list(facts)},
                        "interpretation": {
                            **text,
                            "description": "Explain the implication, uncertainty or competing explanation.",
                        },
                    },
                },
            },
            "experiment": {
                **text,
                "description": "One specific adjustment to test in the next comparable set.",
            },
            "measure": {
                **text,
                "description": "What to compare with the baseline to decide if it helped.",
            },
        },
    }


def parse(answer, facts):
    """Attach measured values from the preview, never from model-generated HTML."""
    raw = json.loads(answer)

    def field(obj, k):
        value = obj[k]
        if not isinstance(value, str) or not value.strip() or len(value) > 1200:
            raise ValueError("Invalid coaching field")
        return value.strip()

    findings = raw["findings"]
    if not isinstance(findings, list) or not 1 <= len(findings) <= 3:
        raise ValueError("Invalid findings")
    selected = {}
    for row in findings:
        ref = field(row, "evidence")
        if ref not in facts:
            raise ValueError("Missing evidence")
        selected.setdefault(
            ref, {**facts[ref], "interpretation": field(row, "interpretation")}
        )
    return {
        "headline": field(raw, "headline"),
        "findings": list(selected.values()),
        "experiment": field(raw, "experiment"),
        "measure": field(raw, "measure"),
    }
