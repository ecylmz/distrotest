#!/usr/bin/env python3
"""P-label sensitivity: re-estimate RQ2 after a review of all 400 recipes. Primary labels stay unchanged.

Reads data/validation/p_label_review.csv, writes data/validation/p_label_sensitivity.json.
"""
from __future__ import annotations

import csv
import hashlib
import json
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
from distrotest_lite.revision_analysis import UNRESOLVED_L, stratified_project_bootstrap, weighted_ratio
from distrotest_lite.statistics import ci95

REVIEW = ROOT / "data/validation/p_label_review.csv"
SAMPLE = json.loads((ROOT / "data/manifests/sample_revision.json").read_text())
LABELS = json.loads((ROOT / "data/derived/automatic_upl_labels_primary.json").read_text())
PROJECT = {r["canonical_upstream"]: r for r in SAMPLE["projects"]}
L_STATE = {(r["canonical_upstream"], r["distribution"]): r["state"] for r in LABELS["l"]}
CATEGORY = {"declared": "P_TEST_DECLARED", "none": "P_NO_CONVENTIONAL_TEST_DECLARATION_RESOLVED",
            "disabled": "P_TEST_EXPLICITLY_DISABLED"}
SCENARIOS = {"primary": set(), "reviewed": {"A"}, "reviewed_strict": {"A", "B"}}
SEED = 20260811


def labels(steps: set[str]) -> dict:
    p = {(r["canonical_upstream"], r["distribution"]): set(r["labels"]) for r in LABELS["p"]}
    for row in csv.DictReader(REVIEW.open()):
        key = (row["canonical_upstream"], row["distribution"])
        if "+".join(sorted(p[key])) != row["primary_labels"] and row["step"] == "A":
            raise SystemExit(f"review does not match the primary labels: {key}")
        if row["step"] in steps:
            p[key] = {CATEGORY[row["reviewed_category"]]}
    return p


def estimate(job: tuple[str, int, str]) -> dict:
    distro, index, scenario = job
    p = labels(SCENARIOS[scenario])
    ids = list(PROJECT)
    positive = lambda c: L_STATE[(c, distro)] == "L_EXECUTION_EVIDENCED"
    member = lambda name: (lambda c: CATEGORY[name] in p[(c, distro)] and L_STATE[(c, distro)] not in UNRESOLVED_L)
    declared, none = member("declared"), member("none")

    def difference(sampled):
        a = weighted_ratio(sampled, PROJECT, positive, declared)
        b = weighted_ratio(sampled, PROJECT, positive, none)
        return None if a is None or b is None else a - b

    result = {"distribution": distro, "scenario": scenario}
    for offset, (name, group) in enumerate((("declared", declared), ("none", none))):
        x, n = sum(positive(c) for c in ids if group(c)), sum(group(c) for c in ids)
        result[name] = {"recipes": sum(CATEGORY[name] in p[(c, distro)] for c in ids), "positive": x, "usable": n,
                        "weighted": weighted_ratio(ids, PROJECT, positive, group)}
    result["difference"] = difference(ids)
    result["difference_ci95"] = ci95(stratified_project_bootstrap(SAMPLE, difference, SEED + 1500 + index))
    return result


if __name__ == "__main__":
    jobs = [(d, i, s) for s in SCENARIOS for i, d in enumerate(("debian", "fedora"))]
    with ProcessPoolExecutor(4) as pool:
        rows = list(pool.map(estimate, jobs))
    output = {"review_sha256": hashlib.sha256(REVIEW.read_bytes()).hexdigest(), "bootstrap_seed_base": SEED, "rows": rows}
    (ROOT / "data/validation/p_label_sensitivity.json").write_text(json.dumps(output, indent=1) + "\n")
    for r in rows:
        print(r["scenario"], r["distribution"], r["declared"], r["none"], round(100 * r["difference"], 1), [round(100 * v, 1) for v in r["difference_ci95"]])
