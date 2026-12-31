#!/usr/bin/env python3
"""Verify selected preprint v1 results from the published supplement."""

import argparse
import csv
import io
import sys
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path
from zipfile import BadZipFile, ZipFile


def rows(archive, name):
    with archive.open(name) as raw:
        with io.TextIOWrapper(raw, encoding="utf-8-sig", newline="") as text:
            return list(csv.DictReader(text))


def rounded(value, places="0.01"):
    return value.quantize(Decimal(places), rounding=ROUND_HALF_UP)


def equals(label, actual, expected):
    if actual != expected:
        raise ValueError(f"{label}: got {actual}, expected {expected}")


def percent(value):
    return Decimal(value.removesuffix("%"))


def decrease(before, after):
    return rounded(100 * (Decimal(before) - Decimal(after)) / Decimal(before))


def main_rounds(archive):
    rounds = rows(archive, "S11_五轮同机对照.csv")
    equals("S11 round count", len(rounds), 7)
    token_changes, cost_changes, pass_changes = [], [], []
    for row in rounds:
        cloud, cloud_n = map(int, row["纯云端通过"].split("/"))
        local, local_n = map(int, row["协同方法通过"].split("/"))
        equals("S11 paired task count", local_n, cloud_n)
        change = rounded(Decimal(100 * (local - cloud)) / cloud_n)
        equals("S11 hidden pass change", change, Decimal(row["通过率差百分点"]))
        pass_changes.append(change)
        token_changes.append(percent(row["词元降幅"]))
        cost_changes.append(percent(row["费用降幅"]))
    for label, values, expected, unit in (
        ("cloud token reduction", token_changes, ("49.12", "72.96"), "%"),
        ("cloud cost reduction", cost_changes, ("35.32", "61.39"), "%"),
        ("hidden full-pass change", pass_changes, ("-7.45", "6.55"), " pp"),
    ):
        low, high = min(values), max(values)
        equals(f"S11 {label} range", (low, high), tuple(map(Decimal, expected)))
        yield f"  {label}: {low} to {high}{unit}"


def review_comparison(archive):
    data = rows(archive, "S13_请求与回看.csv")
    arms = {r["项目"]: r for r in data if r["部分"] == "三组对照"}
    for name, label, expected in (
        ("纯云端方法", "Cloud only", (635, 7067236, 58)),
        ("提交后再审阅", "Mandatory cloud review", (658, 7405989, 57)),
        ("本地做完后结束", "Stop after local completion", (410, 3709343, 54)),
    ):
        arm = arms[name]
        passes, task_count = map(int, arm["变化或说明"].split("；")[0].removeprefix("隐藏整题通过 ").split("/"))
        equals(f"S13 {label} task count", task_count, 94)
        requests, tokens = int(arm["纯云端"]), int(arm["协同或对照"])
        equals(f"S13 {label}", (requests, tokens, passes), expected)
        yield f"  {label}: {requests} requests, {tokens:,} cloud tokens, {passes}/94 hidden passes"
    rewrites = [r for r in data if r["部分"] == "重写核对"]
    recovered = sum(
        "整题通过" not in r["纯云端"] and "整题通过" in r["协同或对照"]
        for r in rewrites
    )
    equals("S13 rewrite count and recovered full passes", (len(rewrites), recovered), (10, 1))
    yield f"  Full passes recovered in the rewrite audit: {recovered}/{len(rewrites)}"


def local_closeout(archive):
    tasks = rows(archive, "S16_3070Ti_20261230_逐题.csv")
    summary_rows = {r["项目"]: r for r in rows(archive, "S16_3070Ti_20261230_汇总.csv")}
    summary = {key: (r["纯云端方法"], r["协同方法"]) for key, r in summary_rows.items()}
    count = len(tasks)
    equals("S16 task count", count, 290)
    equals("S16 unique task count", len({r["题号"] for r in tasks}), count)
    passes, requests, tokens, costs = [], [], [], []
    paired = []
    for arm in ("纯云端", "协同方法"):
        outcomes = [int(r[arm + "整题通过"]) for r in tasks]
        if not set(outcomes) <= {0, 1}:
            raise ValueError("S16 hidden pass indicators must be 0 or 1")
        paired.append(outcomes)
        passes.append(f"{sum(outcomes)}/{count}")
        requests.append(sum(int(r[arm + "请求"]) for r in tasks))
        token_classes = [sum(int(r[arm + field]) for r in tasks) for field in ("未命中输入", "缓存读取", "输出")]
        tokens.append(sum(token_classes))
        uncached, cached, output = token_classes
        # Reported off-peak CNY per million tokens. Output already includes reasoning tokens.
        costs.append(rounded((uncached + Decimal("0.02") * cached + 4 * output) / 1_000_000, "0.000001"))

    equals("S16 hidden passes", tuple(passes), summary["隐藏整题通过"])
    equals("S16 cloud requests", tuple(requests), tuple(map(int, summary["云端请求"])))
    equals("S16 cloud tokens", tuple(tokens), tuple(map(int, summary["词元合计"])))
    equals("S16 estimated costs", tuple(costs), tuple(map(Decimal, summary["估算费用元"])))
    both = sum(cloud and local for cloud, local in zip(*paired))
    solo = tuple(sum(outcomes) - both for outcomes in paired)
    equals("S16 paired hidden outcomes", (both, both, *solo), tuple(map(int, summary["双方都通过"] + summary["仅本侧通过"])))
    yield f"  Hidden full passes: {' -> '.join(passes)} ({both} both, {solo[0]} cloud only, {solo[1]} collaborative only)"
    yield f"  Cloud requests: {requests[0]:,} -> {requests[1]:,} ({decrease(*requests)}% less)"
    yield f"  Cloud tokens: {tokens[0]:,} -> {tokens[1]:,} ({decrease(*tokens)}% less)"
    yield f"  Estimated cloud cost: {costs[0]} -> {costs[1]} CNY ({decrease(*costs)}% less)"
    adjusted_key = "去掉收尾和结束语后的费用元"
    adjusted = tuple(map(Decimal, summary[adjusted_key]))
    adjusted_drop = decrease(*adjusted)
    equals("S16 adjusted cost reduction", adjusted_drop, percent(summary_rows[adjusted_key]["变化"].removeprefix("下降 ")))
    yield f"  Excluding closing requests/remarks (summary only): {adjusted[0]} -> {adjusted[1]} CNY ({adjusted_drop}% less)"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path, help="path to supplementary-20261230.zip")
    args = parser.parse_args()
    try:
        with ZipFile(args.archive) as archive:
            output = [
                "S11 / Table 2 — Seven same-machine comparisons:",
                *main_rounds(archive),
                "S13 / Table 4 — Separate 94-task desktop RTX 5090 comparison:",
                *review_comparison(archive),
                "S16 / Table 5 — Separate 290-task RTX 3070 Ti comparison:",
                *local_closeout(archive),
            ]
    except (OSError, ValueError, KeyError, TypeError, ArithmeticError, csv.Error, BadZipFile) as error:
        parser.exit(1, f"Verification failed: {error}\n")
    print("\n".join(output))
    print("Selected checks passed. No model or hidden tests were run.")


if __name__ == "__main__":
    if sys.stdout.encoding and sys.stdout.encoding.lower() not in ("utf-8", "utf8"):
        sys.stdout.reconfigure(errors="backslashreplace")
    main()
