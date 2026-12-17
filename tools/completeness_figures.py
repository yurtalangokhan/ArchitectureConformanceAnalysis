"""Directly labelled vector plots of discrete operating points and modelled costs."""

from collections import defaultdict
from html import escape
from pathlib import Path

from completeness_evaluation import METHODS

from archdrift.experiments.evaluation import Row

BLUE = "#20518b"
TEAL = "#00695c"


def text(
    x: float, y: float, value: str, size: int = 16, anchor: str = "start", color: str = "#152b40"
) -> str:
    return (
        f'<text x="{x:.2f}" y="{y:.2f}" font-size="{size}" fill="{color}" '
        f'text-anchor="{anchor}">{escape(value)}</text>'
    )


def canvas(title: str, note: str) -> list[str]:
    return [
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 960 530" role="img">',
        f"<title>{escape(title)}</title><desc>{escape(note)}</desc>",
        '<rect width="960" height="530" fill="white"/>',
        '<g font-family="Arial, Helvetica, sans-serif">',
        text(36, 43, title, 25),
        text(36, 74, note, 16, color="#456078"),
    ]


def save(out: Path, lines: list[str]) -> None:
    out.write_text("\n".join([*lines, "</g></svg>", ""]), encoding="utf-8", newline="\n")


def figures(out: Path, risk: list[Row], scenarios: list[Row]) -> None:
    groups: dict[tuple[float, float], list[str]] = defaultdict(list)
    for r in risk:
        groups[float(r["decision_coverage"]), float(r["selective_risk"])].append(r["method"])
    lines = canvas(
        "Selective risk and decision coverage",
        f"Full view · {risk[0]['total']} mutant checks · Identical points share a marker",
    )
    for i in range(6):
        y = 440.0 - i * 64
        x = 90.0 + i * 158
        lines.extend(
            [
                f'<path d="M90 {y}H880 M{x} 120V440" fill="none" stroke="#d7dfe5"/>',
                text(79, y + 5, f"{i * 3}%", 15, "end"),
                text(x, 467, f"{i * 20}%", 15, "middle"),
            ]
        )
    lines.extend(
        [
            text(32, 106, "Risk among definitive decisions", 15),
            text(483, 507, "Decision coverage", 17, "middle"),
        ]
    )
    for (coverage, risk_value), names in groups.items():
        x = 90 + 790 * coverage
        y = 440 - 320 * risk_value / 0.15
        anchor = "end" if coverage > 0.5 else "start"
        edge = x + (-16 if coverage > 0.5 else 16)
        color = BLUE if names[0] == METHODS[0] else TEAL
        lines.append(f'<circle cx="{x:.2f}" cy="{y:.2f}" r="8" fill="{color}"/>')
        for j, name in enumerate([*names, f"{coverage:.1%} coverage, {risk_value:.1%} risk"]):
            lines.append(text(edge, y + 5 + j * 24, name, 17, anchor, color))
    save(out / "risk-coverage.svg", lines)

    bars = canvas(
        "Decision loss under hypothetical costs",
        "Full structural view · Lower loss is preferable · Units are hypothetical",
    )
    costs = {
        r["scenario"]: {
            s["method"]: int(s["loss"]) for s in scenarios if s["scenario"] == r["scenario"]
        }
        for r in scenarios
    }
    profiles: dict[tuple[int, ...], list[str]] = defaultdict(list)
    for m in METHODS:
        profiles[tuple(v[m] for v in costs.values())].append(m)
    maximum = max(max(v) for v in profiles)
    for i, name in enumerate(costs):
        bars.append(text(36, 165 + 75 * i, name, 17))
    for j, (series, names) in enumerate(profiles.items()):
        color = (BLUE, TEAL, "#833166", "#965300")[j]
        x = 36 + 210 * j
        bars.extend(
            [
                f'<rect x="{x}" y="96" width="15" height="15" fill="{color}"/>',
                text(x + 22, 109, " / ".join(names), 16, color=color),
            ]
        )
        h = 54 / len(profiles)
        for i, value in enumerate(series):
            y = 135 + i * 75 + j * h
            w = value / maximum * 570
            bars.extend(
                [
                    f'<rect x="282" y="{y:.1f}" width="{w:.2f}" '
                    f'height="{h - 5:.1f}" fill="{color}"/>',
                    text(292 + w, y + h / 2 + 3, str(value), 15, color=color),
                ]
            )
    bars.append(
        text(36, 513, "Equal bar lengths indicate equal loss across the grouped methods.", 14)
    )
    save(out / "decision-utility.svg", bars)
