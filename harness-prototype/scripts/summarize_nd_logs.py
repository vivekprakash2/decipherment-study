"""Summarize NeuroDecipher training logs: the final evaluation table of each run, then mean and spread across runs.

    python scripts/summarize_nd_logs.py runs/repro_unmodified/seed_*.out [--expected-epochs 1500] [--published 65.9]

Reads the "Epoch: N" evaluation tables that nd/main.py prints (rows mle, flow False, flow True) and takes the last one in
each file. A run that stopped before --expected-epochs is flagged, since its numbers are not final.
"""
import argparse
import re
import statistics
import sys
from pathlib import Path

EPOCH = re.compile(r'\|\s*Epoch:\s*(\d+)\s*\|')
ROW = re.compile(r'\|\s*\S+\s*\|\s*\S+\s*\|\s*(mle|flow)\s*\|\s*(\S+)\s*\|\s*(\S+)\s*\|\s*(\d+)/(\d+)=([0-9.]+)\s*\|')
SETTINGS = ['mle', 'flow False', 'flow True']


def parse(text):
    """Return (last_epoch, {setting: (correct, total, score)}) from the last evaluation table, or (None, {})."""
    epoch, tables = None, {}
    for line in text.splitlines():
        m = EPOCH.search(line)
        if m:
            epoch = int(m.group(1))
            continue
        r = ROW.search(line)
        if r and epoch is not None:
            mode, edit = r.group(1), r.group(2)
            key = 'mle' if mode == 'mle' else f'flow {edit}'
            tables.setdefault(epoch, {})[key] = (int(r.group(4)), int(r.group(5)), float(r.group(6)))
    if not tables:
        return None, {}
    last = max(tables)
    return last, tables[last]


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('logs', nargs='+')
    ap.add_argument('--expected-epochs', type=int, default=1500)
    ap.add_argument('--published', type=float, default=None, help='published accuracy in percent, for comparison')
    args = ap.parse_args(argv)

    rows = []
    print(f'{"log":38s} {"epoch":>6s}  ' + '  '.join(f'{s:>11s}' for s in SETTINGS))
    for path in args.logs:
        epoch, res = parse(Path(path).read_text(encoding='utf8', errors='replace'))
        name = Path(path).name
        if epoch is None:
            print(f'{name:38s} {"none":>6s}  no evaluation table found')
            continue
        flag = '' if epoch >= args.expected_epochs else f'  UNFINISHED (expected {args.expected_epochs})'
        print(f'{name:38s} {epoch:6d}  ' + '  '.join(f'{res[s][2]:11.3f}' if s in res else f'{"-":>11s}' for s in SETTINGS) + flag)
        if epoch >= args.expected_epochs:
            rows.append(res)

    if len(rows) >= 2:
        print(f'\nacross {len(rows)} finished runs (sample std):')
        for s in SETTINGS:
            xs = [r[s][2] for r in rows if s in r]
            if len(xs) >= 2:
                print(f'  {s:11s} mean {statistics.mean(xs):.3f}  std {statistics.stdev(xs):.3f}  min {min(xs):.3f}  max {max(xs):.3f}')
    if args.published is not None:
        print(f'\npublished: {args.published / 100:.3f}')


if __name__ == '__main__':
    main()
