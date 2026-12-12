"""Dependency-light CSV and SVG reports for benchmark comparisons."""

from __future__ import annotations

import csv
from dataclasses import asdict
from html import escape
from pathlib import Path

from duckbench.results import TrialResult


def write_results_csv(path: str | Path, results: list[TrialResult]) -> None:
    if not results:
        raise ValueError("cannot report an empty result set")
    output = Path(path)
    output.parent.mkdir(parents=True, exist_ok=True)
    rows = [asdict(result) for result in results]
    with output.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def write_velocity_svg(path: str | Path, results: list[TrialResult]) -> None:
    """Write an accessible commanded-vs-measured velocity chart."""

    if not results:
        raise ValueError("cannot chart an empty result set")
    width, height = 900, 560
    left, right, top, bottom = 90, 35, 55, 85
    plot_w, plot_h = width - left - right, height - top - bottom
    max_command = max(0.1, *(result.commanded_speed_mps for result in results)) * 1.08
    max_measured = max(
        0.1,
        *(result.commanded_speed_mps for result in results),
        *(max(0.0, result.average_speed_mps) for result in results),
    ) * 1.12

    def x(value: float) -> float:
        return left + max(0.0, value) / max_command * plot_w

    def y(value: float) -> float:
        return top + plot_h - max(0.0, value) / max_measured * plot_h

    groups: dict[str, list[TrialResult]] = {}
    for result in results:
        groups.setdefault(result.configuration, []).append(result)
    colors = ["#f2c612", "#23a6d5", "#e65a8d", "#59b36a"]
    lines = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}">',
        '<rect width="100%" height="100%" fill="#101317"/>',
        '<text x="45" y="32" fill="#f4f6f8" font-family="sans-serif" font-size="22" font-weight="700">Microduck velocity tracking</text>',
    ]
    for tick in range(6):
        command_tick = max_command * tick / 5
        measured_tick = max_measured * tick / 5
        px, py = x(command_tick), y(measured_tick)
        lines.append(f'<line x1="{left}" y1="{py:.1f}" x2="{left + plot_w}" y2="{py:.1f}" stroke="#29313a"/>')
        lines.append(f'<line x1="{px:.1f}" y1="{top}" x2="{px:.1f}" y2="{top + plot_h}" stroke="#20272e"/>')
        lines.append(f'<text x="{left - 12}" y="{py + 5:.1f}" text-anchor="end" fill="#aeb8c2" font-family="sans-serif" font-size="13">{measured_tick:.2f}</text>')
        lines.append(f'<text x="{px:.1f}" y="{top + plot_h + 25}" text-anchor="middle" fill="#aeb8c2" font-family="sans-serif" font-size="13">{command_tick:.2f}</text>')
    lines.append(f'<line x1="{x(0):.1f}" y1="{y(0):.1f}" x2="{x(max_command):.1f}" y2="{y(max_command):.1f}" stroke="#7f8993" stroke-dasharray="7 7"/>')
    lines.append(f'<text x="{left + plot_w / 2:.1f}" y="{height - 28}" text-anchor="middle" fill="#d8dee4" font-family="sans-serif" font-size="15">Commanded forward speed (m/s)</text>')
    lines.append(f'<text x="24" y="{top + plot_h / 2:.1f}" text-anchor="middle" fill="#d8dee4" font-family="sans-serif" font-size="15" transform="rotate(-90 24 {top + plot_h / 2:.1f})">Measured forward speed (m/s)</text>')
    for index, (name, group) in enumerate(sorted(groups.items())):
        color = colors[index % len(colors)]
        ordered = sorted(group, key=lambda item: item.commanded_speed_mps)
        points = " ".join(
            f"{x(item.commanded_speed_mps):.1f},{y(item.average_speed_mps):.1f}"
            for item in ordered
        )
        lines.append(f'<polyline points="{points}" fill="none" stroke="{color}" stroke-width="3"/>')
        for item in ordered:
            lines.append(f'<circle cx="{x(item.commanded_speed_mps):.1f}" cy="{y(item.average_speed_mps):.1f}" r="5" fill="{color}"/>')
        lx = left + 15 + index * 260
        lines.append(f'<line x1="{lx}" y1="{height - 58}" x2="{lx + 28}" y2="{height - 58}" stroke="{color}" stroke-width="4"/>')
        lines.append(f'<text x="{lx + 38}" y="{height - 53}" fill="#e9edf1" font-family="sans-serif" font-size="14">{escape(name)}</text>')
    lines.append('</svg>')
    output = Path(path)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text("\n".join(lines) + "\n", encoding="utf-8")


def survival_rows(results: list[TrialResult]) -> list[dict[str, object]]:
    grouped: dict[tuple[str, float], list[bool]] = {}
    for result in results:
        if result.push_impulse_ns is None:
            raise ValueError("survival results require push impulses")
        grouped.setdefault((result.configuration, result.push_impulse_ns), []).append(
            result.survived
        )
    return [
        {
            "configuration": configuration,
            "push_impulse_ns": impulse,
            "trials": len(outcomes),
            "survivals": sum(outcomes),
            "survival_probability": sum(outcomes) / len(outcomes),
        }
        for (configuration, impulse), outcomes in sorted(grouped.items())
    ]


def write_survival_csv(path: str | Path, rows: list[dict[str, object]]) -> None:
    if not rows:
        raise ValueError("cannot report empty survival rows")
    output = Path(path)
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def write_survival_svg(path: str | Path, rows: list[dict[str, object]]) -> None:
    if not rows:
        raise ValueError("cannot chart empty survival rows")
    width, height = 900, 560
    left, right, top, bottom = 90, 35, 55, 85
    plot_w, plot_h = width - left - right, height - top - bottom
    max_impulse = max(float(row["push_impulse_ns"]) for row in rows) * 1.08

    def x(value: float) -> float:
        return left + value / max_impulse * plot_w

    def y(value: float) -> float:
        return top + (1 - value) * plot_h

    groups: dict[str, list[dict[str, object]]] = {}
    for row in rows:
        groups.setdefault(str(row["configuration"]), []).append(row)
    colors = ["#f2c612", "#23a6d5", "#e65a8d", "#59b36a"]
    lines = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}">',
        '<rect width="100%" height="100%" fill="#101317"/>',
        '<text x="45" y="32" fill="#f4f6f8" font-family="sans-serif" font-size="22" font-weight="700">Microduck lateral-push survival</text>',
    ]
    for tick in range(6):
        probability = tick / 5
        impulse = max_impulse * tick / 5
        py, px = y(probability), x(impulse)
        lines.append(f'<line x1="{left}" y1="{py:.1f}" x2="{left + plot_w}" y2="{py:.1f}" stroke="#29313a"/>')
        lines.append(f'<text x="{left - 12}" y="{py + 5:.1f}" text-anchor="end" fill="#aeb8c2" font-family="sans-serif" font-size="13">{probability:.1f}</text>')
        lines.append(f'<text x="{px:.1f}" y="{top + plot_h + 25}" text-anchor="middle" fill="#aeb8c2" font-family="sans-serif" font-size="13">{impulse:.2f}</text>')
    lines.append(f'<text x="{left + plot_w / 2:.1f}" y="{height - 28}" text-anchor="middle" fill="#d8dee4" font-family="sans-serif" font-size="15">Lateral impulse (N·s)</text>')
    lines.append(f'<text x="24" y="{top + plot_h / 2:.1f}" text-anchor="middle" fill="#d8dee4" font-family="sans-serif" font-size="15" transform="rotate(-90 24 {top + plot_h / 2:.1f})">Survival probability</text>')
    for index, (name, group) in enumerate(sorted(groups.items())):
        color = colors[index % len(colors)]
        ordered = sorted(group, key=lambda item: float(item["push_impulse_ns"]))
        points = " ".join(
            f'{x(float(item["push_impulse_ns"])):.1f},{y(float(item["survival_probability"])):.1f}'
            for item in ordered
        )
        lines.append(f'<polyline points="{points}" fill="none" stroke="{color}" stroke-width="3"/>')
        for item in ordered:
            lines.append(f'<circle cx="{x(float(item["push_impulse_ns"])):.1f}" cy="{y(float(item["survival_probability"])):.1f}" r="5" fill="{color}"/>')
        lx = left + 15 + index * 260
        lines.append(f'<line x1="{lx}" y1="{height - 58}" x2="{lx + 28}" y2="{height - 58}" stroke="{color}" stroke-width="4"/>')
        lines.append(f'<text x="{lx + 38}" y="{height - 53}" fill="#e9edf1" font-family="sans-serif" font-size="14">{escape(name)}</text>')
    lines.append('</svg>')
    output = Path(path)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text("\n".join(lines) + "\n", encoding="utf-8")
