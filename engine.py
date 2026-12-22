"""Deterministic evaluation and practice planning. No web or database access."""

import random
import re
import statistics
from collections import Counter, defaultdict
from decimal import Decimal

SUBJECTS = ["Physics", "Chemistry", "Mathematics"]
rng = random.SystemRandom()


def valid(q, value):
    if not isinstance(value, str) or len(value) > 20:
        return False
    if value == "":
        return True
    if q["kind"] == "single":
        return value in list("ABCD")
    if q["kind"] == "multiple":
        return bool(re.fullmatch("A?B?C?D?", value))
    return bool(
        re.fullmatch(
            r"-?[0-9]+"
            if q["kind"] == "integer"
            else r"-?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)",
            value,
        )
    )


def grade(q, value):
    key = q.get("key")
    if not key or q.get("issues"):
        return "ungraded", 0
    if not value:
        return "blank", 0
    if not valid(q, value):
        raise ValueError("Invalid response")
    if q["kind"] in ("integer", "numeric"):
        bounds = key.split("..")
        ok = (
            Decimal(bounds[0]) <= Decimal(value) <= Decimal(bounds[1])
            if len(bounds) == 2
            else any(Decimal(value) == Decimal(x) for x in key.split("|"))
        )
    else:
        truth = set(key.split(","))
        ok = set(value) == truth
        if q["kind"] == "multiple" and set(value) < truth:
            return "partial", len(value)
    return ("correct", q["points"]) if ok else ("wrong", q["penalty"])


def summarize(a, bank):
    state = a["state"]
    answers = state.get("answers", {})
    rows = []
    steps = state.get("visits", [])
    byid = defaultdict(list)
    transitions = 0
    previous = ""
    for i, step in enumerate(steps):
        byid[step["id"]].append((i + 1, step))
        subject = bank[step["id"]]["subject"]
        transitions += int(bool(previous) and previous != subject)
        previous = subject
    for id in a["ids"]:
        q = bank[id]
        value = answers.get(id, "")
        status, points = grade(q, value)
        path = byid[id]
        initial = path[0][1].get("answer", "") if path else ""
        delta = points - grade(q, initial)[1] if len(path) > 1 else 0
        rows.append(
            {
                "id": id,
                "status": status,
                "marks": points,
                "value": value,
                "key": q.get("key"),
                "delta": delta,
                "seconds": sum(v["time"] for _, v in path),
                "orders": [i for i, v in path],
                "changes": sum(v.get("changes", 0) for _, v in path),
                "solved": bool(q["solution"]),
                "issues": q.get("issues", []),
            }
        )
    return {
        "rows": rows,
        "switches": transitions,
        "score": sum(r["marks"] for r in rows),
        "active": sum(r["seconds"] for r in rows),
        "elapsed": max(0, min(a["finish"], a["deadline"]) - a["start"]),
        "maximum": sum(
            bank[r["id"]]["points"] for r in rows if r["status"] != "ungraded"
        ),
    }


def train(chronology):
    """Fit one recency weight per series by rolling one-step absolute error.

    All features for each prediction precede its target. Shrink towards equal
    weights on short series. These are practice baselines, not exam forecasts.
    """

    def baseline(seq, decay):
        w = [decay**i for i in reversed(range(len(seq)))]
        return sum(v * i for v, i in zip(seq, w)) / sum(w)

    if not chronology:
        return {}

    def loss(d):
        errors = [
            abs(baseline(chronology[:t], d) - chronology[t])
            for t in range(3, len(chronology))
        ]
        return statistics.mean(errors) if errors else 0

    d = min((1.0, 0.9, 0.7, 0.5), key=lambda x: loss(x) + 3 * (1 - x))
    return {
        "n": len(chronology),
        "decay": d,
        "baseline": round(baseline(chronology, d), 1),
        "variability": round(statistics.pstdev(chronology), 1),
        "training_error": round(loss(d), 1) if len(chronology) > 3 else None,
    }


def profile(papers, history, attempts, bank):
    """Chronological examples and rolling, normalized features for the coach."""
    result = {}
    for exam in ("Main", "Advanced"):
        examples = []
        for p in sorted(papers, key=lambda p: p["date"]):
            if p["exam"] != exam or p["id"] not in history:
                continue
            h = history[p["id"]]
            examples.append([h["score"], p["maximum"], *h["subjects"], h["percentile"]])
        qs = [
            r
            for a in attempts
            if a["exam"] == exam and a.get("report")
            for r in a["report"]["rows"]
        ]
        features = {}
        for i, sub in enumerate(SUBJECTS):
            recent = [round(300 * x[2 + i] / x[1], 1) for x in examples]
            subrows = [q for q in qs if bank[q["id"]]["subject"] == sub]
            full = [
                a
                for a in reversed(attempts)
                if a.get("report") and a["exam"] == exam and a["mode"] == "Full"
            ]
            series = recent + [
                100
                * sum(
                    row["marks"]
                    for row in a["report"]["rows"]
                    if bank[row["id"]]["subject"] == sub
                )
                / max(
                    1,
                    sum(
                        bank[row["id"]]["points"]
                        for row in a["report"]["rows"]
                        if bank[row["id"]]["subject"] == sub
                    ),
                )
                for a in full
            ]
            model = train(series)
            # Smooth practice accuracy toward the full-paper baseline until
            # enough actual responses are available for this account.
            marked = [r for r in subrows if r["status"] not in ("blank", "ungraded")]
            strength = (
                model.get("baseline", 50) * 0.12
                + sum(r["marks"] / bank[r["id"]]["points"] for r in marked)
            ) / (12 + len(marked))
            features[sub] = {
                "model": model,
                "strength": round(max(0, min(1, strength)), 3),
                "last3_pct": round(statistics.mean(recent[-3:]), 1) if recent else None,
                "upper_quartile_pct": sorted(recent)[int(0.75 * len(recent))]
                if recent
                else None,
                "practice": dict(Counter(q["status"] for q in subrows)),
                "lost_to_negatives": -sum(min(0, q["marks"]) for q in subrows),
                "median_active_seconds": round(
                    statistics.median([q["seconds"] for q in subrows])
                )
                if subrows
                else None,
            }
        result[exam] = {
            "historical_rows_total_max_P_C_M_percentile": examples,
            "subjects": features,
        }
    return result


def review_queue(attempts, now):
    """Only completed attempts establish a learning history.
    Immediate corrections don't advance a spaced review stage.
    """
    records = {}
    for a in sorted(attempts, key=lambda a: a.get("finish") or 0):
        if not a.get("report"):
            continue
        for row in a["report"]["rows"]:
            id = row["id"]
            if row["status"] in ("wrong", "partial"):
                records[id] = {
                    "stage": 0,
                    "due": a["finish"] + 86400,
                    "loss": 1 + records.get(id, {}).get("loss", 0),
                }
            elif (
                id in records
                and row["status"] == "correct"
                and a["finish"] >= records[id]["due"]
            ):
                entry = records[id]
                entry["stage"] += 1
                if entry["stage"] == 4:
                    del records[id]
                else:
                    entry["due"] = a["finish"] + [1, 3, 7, 14][entry["stage"]] * 86400
    for entry in records.values():
        entry["ready"] = now >= entry["due"]
    return records


def plan(config, papers, bank, attempts, bookmarks, due=()):
    exam = config["exam"]
    subject = config.get("subject", "All")
    pool = config.get("pool", "all")
    qty = config["count"]
    if (
        type(qty) != int
        or not 1 <= qty <= 225
        or subject not in SUBJECTS + ["All"]
        or exam not in ["Main", "Advanced"]
    ):
        raise ValueError("Choose a valid test length and subject.")
    last = {}
    for a in sorted(attempts, key=lambda a: a.get("finish") or 0):
        if a.get("report"):
            for row in a["report"]["rows"]:
                last[row["id"]] = row["status"]

    def eligible(q):
        status = last.get(q["id"])
        return {
            "all": True,
            "mistakes": status in ("wrong", "partial"),
            "unattempted": status in (None, "blank"),
            "skipped": status == "blank",
            "saved": q["id"] in bookmarks,
            "due": q["id"] in due,
        }.get(pool, False)

    groups = defaultdict(list)
    weights = Counter()
    # Match the proportions of the chosen pattern across available items.
    for p in papers:
        if p["exam"] != exam:
            continue
        for q in p["items"]:
            if subject not in ("All", q["subject"]) or q["issues"]:
                continue
            group = (q["subject"], q["kind"])
            if config.get("pattern", "all") in ("all", p["id"]):
                weights[group] += 1
            if eligible(q):
                groups[group].append(q)
    available = sum(len(groups[g]) for g in weights)
    if qty > available:
        raise ValueError(
            f"Only {available} matching questions. Reduce the count or widen the filter."
        )
    counts = Counter()
    for i in range(qty):
        allowed = [g for g in weights if counts[g] < len(groups[g])]
        chosen = max(
            allowed, key=lambda g: (weights[g] / (counts[g] + 0.5), rng.random())
        )
        counts[chosen] += 1
    candidates = []
    for group, n in counts.items():
        sample = rng.sample(groups[group], min(len(groups[group]), max(12, n * 3)))
        candidates.append(
            {
                "subject": group[0],
                "kind": group[1],
                "take": n,
                "options": [q["id"] for q in sample],
            }
        )
    return candidates


def choose(groups, bank, selection=None, learner=None):
    ids = []
    idx = 0
    for group in groups:
        opts = group["options"]
        count = group["take"]
        if selection is not None:
            picks = [
                i - idx
                for i in selection
                if type(i) == int and idx <= i < idx + len(opts)
            ]
            if len(set(picks)) != count:
                raise ValueError(
                    "The AI missed a quota. Retry, or choose local balancing."
                )
            chosen = [opts[i] for i in dict.fromkeys(picks)]
        else:
            ordered = sorted(opts, key=lambda x: bank[x]["challenge"])
            strength = learner[group["subject"]]["strength"] if learner else 0.5
            # Cover the full difficulty range, shifting sampling within each
            # band toward easier or harder items according to the local fit.
            chosen = []
            for i in range(count):
                band = ordered[i * len(opts) // count : (i + 1) * len(opts) // count]
                ix = int(rng.triangular(0, len(band), strength * len(band)))
                chosen.append(band[min(ix, len(band) - 1)])
        idx += len(opts)
        rng.shuffle(chosen)
        ids.extend(chosen)
    return sorted(
        ids,
        key=lambda id: (
            SUBJECTS.index(bank[id]["subject"]),
            ["single", "multiple", "numeric", "integer"].index(bank[id]["kind"]),
        ),
    )
