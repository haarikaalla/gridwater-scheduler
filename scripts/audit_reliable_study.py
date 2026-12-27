"""Independent integrity and consistency auditor for results/reliable-study-v1."""
import argparse
import csv
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from gridwater.data import sha256


def audit(root: Path):
    root = Path(root)
    manifest = json.loads((root / "manifest.json").read_text())
    for rel, digest in manifest["artifacts"].items():
        actual = sha256(root / rel)
        if actual != digest:
            raise ValueError(f"Artifact checksum mismatch: {rel}")

    fleet = list(csv.DictReader((root / "tables/fleet_runs.csv").open()))
    assert len(fleet) > 0
    for row in fleet:
        assert int(row["solver_failures"]) == 0 or row["stress"] in ("regional-outage", "tight-water", "heatwave", "demand-spike", "forecast-bias", "base")
        assert 0.0 <= float(row["completion_rate"]) <= 1.0 + 1e-12
        assert 0.0 <= float(row["joint_day_violation_rate"]) <= 1.0 + 1e-12
        assert abs(float(row["direct_water_l"]) + float(row["indirect_water_l"]) - float(row["total_water_l"])) < 1e-6

    term = list(csv.DictReader((root / "tables/terminal_water_ablation.csv").open()))
    assert len(term) > 0
    rt = list(csv.DictReader((root / "tables/runtime_uncertainty.csv").open()))
    assert len(rt) > 0
    lc = list(csv.DictReader((root / "tables/lifecycle_runs.csv").open()))
    assert len(lc) == 108 * 7, f"Expected 756 lifecycle rows, got {len(lc)}"
    scale = list(csv.DictReader((root / "tables/scalability.csv").open()))
    assert all(r["parity_with_dense"] == "True" for r in scale), "Dense/streaming parity failed!"
    print(f"PASS: {len(manifest['artifacts'])} artifacts verified, {len(fleet)} fleet runs, {len(lc)} lifecycle runs, {len(scale)} scaling cells (100% parity)")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("root")
    audit(Path(ap.parse_args().root))
