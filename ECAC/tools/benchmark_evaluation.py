"""Measure a single method per fresh process. The parent alternates the order."""

import ctypes
import json
import os
import platform
import subprocess
import sys
from collections import Counter
from importlib.metadata import version
from pathlib import Path
from statistics import median
from time import perf_counter_ns

from archdrift.analysis.ecac import Verdict
from archdrift.analysis.fusion import reconstruct_observed_graph
from archdrift.experiments.ecac import METHODS
from archdrift.experiments.evaluation import (
    EXPANDED,
    FULL,
    ROLES,
    Row,
    decide,
    fingerprint,
    inputs,
    roster,
    signature,
)
from archdrift.experiments.evaluation_replay import document, table
from archdrift.model.graph import ReconstructionMode

ROOT = Path(__file__).resolve().parents[1]


def peak_rss() -> int:
    if sys.platform == "win32":
        # PROCESS_MEMORY_COUNTERS, including PeakWorkingSetSize in bytes.
        class Counters(ctypes.Structure):
            _fields_ = [
                ("cb", ctypes.c_uint32),
                ("faults", ctypes.c_uint32),
                ("peak", ctypes.c_size_t),
                ("rest", ctypes.c_size_t * 7),
            ]

        data = Counters()
        data.cb = ctypes.sizeof(data)
        if not ctypes.windll.psapi.GetProcessMemoryInfo(
            ctypes.c_void_p(-1), ctypes.byref(data), data.cb
        ):
            raise OSError("GetProcessMemoryInfo failed")
        return int(data.peak)
    import resource

    return int(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss) * (
        1 if sys.platform == "darwin" else 1024
    )


def worker(method: str) -> Row:
    pairs = roster(ROOT)
    graph_ns = evaluation_ns = 0
    volume: Counter[str] = Counter()
    files: list[str] = []
    hashes = []
    for pair in pairs:
        for role in ROLES:
            scope = f"{pair.mid}/{EXPANDED}/{FULL}/1/100/None/{role}"
            files.extend(dict.fromkeys(pair.files(role)))
            t = perf_counter_ns()
            data = inputs(ROOT, pair, role)
            view = reconstruct_observed_graph(
                system_id=pair.case.system_id,
                variant="baseline" if role == "baseline" else pair.mid,
                revision=pair.pin,
                candidates=data.candidates,
                mode=ReconstructionMode.FUSED,
            )
            u = perf_counter_ns()
            decisions = decide(view, pair, scope, method)
            v = perf_counter_ns()
            graph_ns += u - t
            evaluation_ns += v - u
            hashes.append(signature(view, decisions))
            refs = {
                e.fingerprint()
                for support in view.relation_support
                for e in support.evidence
                if e.locator
            }
            volume.update(
                graphs=1,
                observations=len(data.candidates),
                nodes=len(view.graph.nodes),
                edges=len(view.graph.relations),
                checks=len(decisions),
                located_edges=sum(
                    any(e.locator for e in s.evidence) for s in view.relation_support
                ),
                support_records=sum(len(c.evidence) for c in data.candidates),
                definitive=sum(d.verdict != Verdict.UNKNOWN for d in decisions),
                located_decisions=sum(
                    d.verdict != Verdict.UNKNOWN and bool(d.support) and set(d.support) <= refs
                    for d in decisions
                ),
            )
    return dict(
        method=method,
        signature=fingerprint(hashes),
        replay_ms=(graph_ns + evaluation_ns) / 1e6,
        reconstruction_ms=graph_ns / 1e6,
        decision_ms=evaluation_ns / 1e6,
        peak_rss_bytes=peak_rss(),
        **volume,
        logical_bytes=sum((ROOT / p).stat().st_size for p in files),
        unique_paths=len(set(files)),
        distinct_path_bytes=sum((ROOT / p).stat().st_size for p in set(files)),
        provenance_coverage=volume["located_decisions"] / volume["definitive"],
    )


def expected_signatures(rows: list[Row]) -> dict[str, str]:
    return {
        method: fingerprint(
            [
                r[role + "_signature"]
                for r in rows
                if (r["method"], r["profile"], r["view"]) == (method, EXPANDED, FULL)
                for role in ROLES
            ]
        )
        for method in METHODS
    }


def benchmark(out: Path, repetitions: int, signatures: dict[str, str]) -> None:
    samples: list[Row] = []
    for rep in range(1, repetitions + 1):
        for method in METHODS if rep % 2 else METHODS[::-1]:
            print(f"Benchmark {rep} {method}", flush=True)
            result = json.loads(
                subprocess.check_output(
                    [sys.executable, str(Path(__file__).resolve()), method], cwd=ROOT
                )
            )
            if result["signature"] != signatures[method]:
                raise ValueError("Replay changed graph support or assessment")
            samples.append({"trial": rep, "sequence": len(samples) + 1, **result})
    table(out / "performance.csv", samples)
    summarize_trials(out, samples)
    document(
        out / "environment.json",
        dict(
            os=platform.platform(),
            machine=platform.machine(),
            processor=platform.processor(),
            logical_cpus=os.cpu_count(),
            python=platform.python_version(),
            dependencies={p: version(p) for p in ("pydantic", "PyYAML", "networkx")},
            memory="PeakWorkingSetSize" if sys.platform == "win32" else "ru_maxrss",
        ),
    )


def summarize_trials(out: Path, samples: list[Row]) -> None:
    summary = []
    for method in METHODS:
        part = [s for s in samples if s["method"] == method]
        for metric in ("reconstruction_ms", "decision_ms", "replay_ms", "peak_rss_bytes"):
            values = [s[metric] for s in part]
            center = median(values)
            summary.append(
                dict(
                    method=method,
                    metric=metric,
                    trials=len(part),
                    median=center,
                    mad=median(abs(x - center) for x in values),
                    minimum=min(values),
                    maximum=max(values),
                )
            )
    table(out / "performance-summary.csv", summary)


if __name__ == "__main__":
    print(json.dumps(worker(sys.argv[1])))
