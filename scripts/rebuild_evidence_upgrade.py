"""One-command rebuild of corrected reliability and comparator evidence."""
import argparse
import subprocess
import sys
from pathlib import Path


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--output', required=True)
    p.add_argument('--source-root', default='results/comparator-guard-v1/sources')
    args = p.parse_args()
    out = Path(args.output)
    if out.exists():
        raise ValueError('Use a fresh output directory')
    out.mkdir(parents=True)
    commands = [
        ['scripts/run_reliable_study.py', '--config', 'configs/corrected_reliable_study.json', '--output', str(out/'reliability')],
        ['scripts/run_comparator_guard.py', '--source-root', args.source_root, '--output', str(out/'guard')],
        ['scripts/audit_evidence_upgrade.py', '--reliability', str(out/'reliability'), '--guard', str(out/'guard')],
    ]
    for command in commands:
        subprocess.run([sys.executable, *command], check=True)


if __name__ == '__main__':
    main()
