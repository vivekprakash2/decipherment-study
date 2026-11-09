"""Damage sweep with the edit-distance reference predictor on Ugaritic-Hebrew (small file).

This checks that the harness produces sensible degradation curves end to end. The edit-distance
predictor is a stand-in, not one of the project's methods.

    python scripts/sweep_demo.py [path/to/uga-heb.small.no_spe.cog]
"""
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from harness import baselines, corruption as C
from harness.dataset import read_cog
from harness.evaluate import evaluate
from harness.rundir import write_run

DEFAULT = Path(__file__).resolve().parents[1] / 'data/raw/ugaritic_hebrew/uga-heb.small.no_spe.cog'
path = Path(sys.argv[1]) if len(sys.argv) > 1 else DEFAULT
orig = read_cog(path, 'uga-no_spe', 'heb-no_spe')

settings = [('clean', [])]
for pattern in ('uniform', 'contiguous'):
    for marked in (True, False):
        for rate in (0.1, 0.3, 0.5):
            settings.append((f'damage {pattern:10s} {"marked  " if marked else "unmarked"} {rate:.0%}',
                             [('damage', dict(rate=rate, pattern=pattern, marked=marked))]))
settings.append(('sign_values bijective 100%', [('sign_values', dict(mode='bijective', fraction=1.0))]))
settings.append(('size keep 25%', [('size', dict(keep_fraction=0.25))]))

print(f'{"setting":38s} {"scored":>6s} {"A@1":>6s} {"A@10":>6s} {"MRR":>6s}   floor A@10')
with tempfile.TemporaryDirectory() as tmp:
    for name, steps in settings:
        ds, stats = orig, []
        for axis, params in steps:
            ds, st = C.AXES[axis](ds, seed=0, **params)
            stats.append(st)
        run = write_run(ds, orig, stats, Path(tmp) / 'run')
        baselines.run(run, 'edit', Path(tmp) / 'p.tsv')
        r = evaluate(run, Path(tmp) / 'p.tsv')
        print(f'{name:38s} {r["n_scored"]:6d} {r["A@1"]:6.3f} {r["A@10"]:6.3f} {r["MRR"]:6.3f}   {r["floor"]["A@10"]:.4f}')
