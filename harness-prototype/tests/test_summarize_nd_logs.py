import importlib.util
from pathlib import Path

spec = importlib.util.spec_from_file_location('summarize_nd_logs', Path(__file__).resolve().parents[1] / 'scripts/summarize_nd_logs.py')
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)

# Copied from a real run on the A40 (seed 1234), plus an earlier table.
FINISHED = """
          |                            Epoch: 10                            |
          +------------+------------+------+-------+----------+---------------+
          | lost       | known      | mode | edit  | capacity | score         |
          +------------+------------+------+-------+----------+---------------+
          | uga-no_spe | heb-no_spe | mle  | None  | None     | 21/221=0.095  |
          | uga-no_spe | heb-no_spe | flow | False | 3        | 13/221=0.059  |
          | uga-no_spe | heb-no_spe | flow | True  | 3        | 4/221=0.018   |
          +------------+------------+------+-------+----------+---------------+
          |                            Epoch: 1500                            |
          +------------+------------+------+-------+----------+---------------+
          | lost       | known      | mode | edit  | capacity | score         |
          +------------+------------+------+-------+----------+---------------+
          | uga-no_spe | heb-no_spe | mle  | None  | None     | 122/221=0.552 |
          | uga-no_spe | heb-no_spe | flow | False | 3        | 122/221=0.552 |
          | uga-no_spe | heb-no_spe | flow | True  | 3        | 126/221=0.570 |
          +------------+------------+------+-------+----------+---------------+
          |                 Epoch: 1500                  |
          +-------------+------------+----------+--------+
          | name        | value      | weight   | mean   |
          | grad_norm   | 481644.469 | 41030    | 11.739 |
"""


def test_parse_takes_last_evaluation_table():
    epoch, res = mod.parse(FINISHED)
    assert epoch == 1500
    assert res['mle'] == (122, 221, 0.552)
    assert res['flow False'] == (122, 221, 0.552)
    assert res['flow True'] == (126, 221, 0.570)


def test_parse_ignores_metric_tables_and_handles_empty():
    assert mod.parse('no tables here') == (None, {})


def test_main_flags_unfinished_runs_and_reports_spread(tmp_path, capsys):
    a, b, c = tmp_path / 'seed_1.out', tmp_path / 'seed_2.out', tmp_path / 'seed_3.out'
    a.write_text(FINISHED)
    b.write_text(FINISHED.replace('126/221=0.570', '140/221=0.633'))
    c.write_text(FINISHED.split('Epoch: 1500')[0])  # stopped at epoch 10
    mod.main([str(a), str(b), str(c), '--published', '65.9'])
    out = capsys.readouterr().out
    assert 'UNFINISHED' in out and 'across 2 finished runs' in out
    assert 'published: 0.659' in out


def test_adapter_removes_only_checkpoints(tmp_path):
    spec2 = importlib.util.spec_from_file_location('nd_adapter', Path(__file__).resolve().parents[1] / 'adapters/neurodecipher.py')
    adapter = importlib.util.module_from_spec(spec2)
    spec2.loader.exec_module(adapter)  # NeuroDecipher itself is imported lazily, so this works without it
    log = tmp_path / 'log' / '10-16' / 'HarnessRun-16:08:54'
    log.mkdir(parents=True)
    (log / 'saved.latest').write_bytes(b'x' * 1000)
    (log / 'saved.150').write_bytes(b'y' * 500)
    (log / 'log').write_text('keep me')
    (tmp_path / 'input.cog').write_text('keep me too')
    assert adapter.remove_checkpoints(tmp_path) == 1500
    assert sorted(p.name for p in log.iterdir()) == ['log']
    assert (tmp_path / 'input.cog').exists()
    assert adapter.remove_checkpoints(tmp_path) == 0


def _adapter():
    spec2 = importlib.util.spec_from_file_location('nd_adapter2', Path(__file__).resolve().parents[1] / 'adapters/neurodecipher.py')
    adapter = importlib.util.module_from_spec(spec2)
    spec2.loader.exec_module(adapter)
    return adapter


def test_inc_default_is_unchanged_and_auto_scales_with_cognates():
    a = _adapter()
    assert a.resolve_inc('50', 221) == 50 and a.resolve_inc('50', 866) == 50       # default keeps the published behavior
    assert a.resolve_inc('auto', 250) == 50 and a.resolve_inc('auto', 221) == 45
    assert a.resolve_inc('auto', 866) == 174 and a.resolve_inc('auto', 787) == 158
    assert 5 * a.resolve_inc('auto', 866) >= 866                                    # all cognates trusted by round 6
    assert a.resolve_inc('7', 10) == 7


def test_schedule_warning_fires_only_when_the_schedule_falls_short():
    a = _adapter()
    assert a.schedule_warning(10, 50, 221) is None and a.schedule_warning(10, 50, 450) is None
    msg = a.schedule_warning(10, 50, 866)
    assert msg and '450 of the 866' in msg and '--inc 97' in msg
    assert a.schedule_warning(10, a.resolve_inc('auto', 866), 866) is None


def test_build_config_carries_inc_and_preset_values():
    a = _adapter()
    cfg = a.build_config('paper', '/x/input.cog', 866, 174)
    assert cfg['inc'] == 174 and cfg['num_cognates'] == 866 and cfg['num_rounds'] == 10
    assert cfg['eval_interval'] == 1500 and cfg['cog_path'] == '/x/input.cog'
    assert a.build_config('paper', 'p', 221, 50)['capacity'] == 3
