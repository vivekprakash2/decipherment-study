import csv
import gzip
import importlib.util
import json
import sys
from collections import Counter
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def _load(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / 'scripts' / f'{name}.py')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


team = _load('team_runs')
collect = _load('collect_results')
table = _load('results_table')
status = _load('sweep_status')
wrj = _load('write_result_json')
rescore = _load('rescore_edit')


def check_split(runs, total, shares):
    assert len(runs) == total
    assert len({(r['sweep'], r['task']) for r in runs}) == len(runs)
    assert sorted(Counter(r['person'] for r in runs).values()) == shares
    for person in team.PEOPLE:
        mine = [r for r in runs if r['person'] == person]
        assert {r['seed'] for r in mine} == {team.PEOPLE.index(person) + 1, 5}
        first = Counter(r['version'] for r in runs if r['person'] == team.PEOPLE[0])
        assert all(abs(n - first[v]) <= 1 for v, n in Counter(r['version'] for r in mine).items())   # the same mix, give or take one seed-5 run
        assert abs(team.hours(mine) - team.hours(runs) / 4) < 1


def test_every_remaining_run_is_assigned_once_and_the_shares_are_equal():
    runs = team.all_runs()
    check_split(runs, 700 + 80 + 40 - 225, [148, 149, 149, 149])
    assert 'got_noisy' not in {r['version'] for r in runs}


def test_deferred_gothic_noisy_runs_come_back_without_moving_anyone_elses():
    runs, everything = team.all_runs(), team.all_runs(include_deferred=True)
    check_split(everything, 700 + 80 + 40, [205, 205, 205, 205])
    assert {(r['sweep'], r['task'], r['person']) for r in runs} <= {(r['sweep'], r['task'], r['person']) for r in everything}


def test_order_of_work_puts_your_seed_first_and_gothic_noisy_last():
    mine = sorted((r for r in team.all_runs(include_deferred=True) if r['person'] == 'vivek'), key=lambda r: r['order'])
    own = [r for r in mine if r['seed'] == 2]
    assert mine[:len(own)] == own
    assert own[0]['version'] == 'uga_noisy' and own[-1]['version'] == 'got_noisy' and own[-1]['sweep'] == 'd27_sweep'


def test_compress_writes_slurm_arrays_that_expand_to_the_same_tasks():
    for ids in ([2, 7, 12, 17, 30, 31], [1], [1, 3], [1, 3, 5, 6, 7, 20], list(range(4, 700, 20))):
        assert status.parse_tasks(team.compress(ids)) == sorted(ids)
    assert team.compress(range(2, 700, 5)) == '2-697:5'


def fake_run(folder, name, a1=0.5):
    run = Path(folder) / name
    (run / 'eval').mkdir(parents=True)
    (run / 'eval' / 'items.tsv').write_text('id\toriginal\tform\tgold\n0\tab\tab\tx\n1\tcd\tc?\ty|z\n2\tnoise\tnoise\t\n', encoding='utf8')
    (run / 'eval' / 'dropped.tsv').write_text('id\toriginal\tgold\n3\tef\tw\n', encoding='utf8')
    (run / 'eval' / 'known_vocab.txt').write_text('x\ny\nz\nq\nw\n', encoding='utf8')
    (run / 'eval' / 'split.tsv').write_text('id\tsplit\n0\ttrain_cognate\n1\tunseen\n2\tunseen\n3\tunseen\n', encoding='utf8')
    (run / 'nd_preds.tsv').write_text('0\tq\tx\n1\tz\n', encoding='utf8')
    (run / 'edit_preds.tsv').write_text('0\tx\n1\tq\n', encoding='utf8')
    ev = {'n_scored': 3, 'n_dropped': 1, 'n_pool': 9, 'A@1': a1, 'A@10': 0.7, 'MRR': 0.6, 'floor': {'A@10': 0.1},
          'splits': {'unseen': {'n_scored': 2, 'A@1': 0.5, 'A@10': 0.5, 'MRR': 0.5}}}
    for name_ in ('nd_eval.json', 'edit_eval.json'):
        (run / name_).write_text(json.dumps(ev))
    (run / 'manifest.json').write_text(json.dumps({'axes': [], 'items_scored': 2}))
    result = wrj.build(run, 'got_noisy', 'damage_x', 'damage', 'rate=0.1', 0.1, 1, 60, 'A40', 'abc', 'v1')
    (run / 'result.json').write_text(json.dumps(result))
    return run


def test_publish_copies_the_small_files_and_a_word_table(tmp_path):
    run = fake_run(tmp_path / 'runs', 'got_noisy_damage_x_seed1')
    assert collect.publish(run, tmp_path / 'results') == ''
    out = tmp_path / 'results' / run.name
    assert sorted(p.name for p in out.iterdir()) == ['edit_eval.json', 'manifest.json', 'nd_eval.json', 'result.json', 'words.tsv.gz']
    words = list(csv.DictReader(gzip.open(out / 'words.tsv.gz', 'rt', encoding='utf8'), delimiter='\t'))
    assert [(w['id'], w['split'], w['kept'], w['nd_rank'], w['nd_top1'], w['edit_rank']) for w in words] == [
        ('0', 'train_cognate', '1', '2', 'q', '1'), ('1', 'unseen', '1', '1', 'z', ''), ('3', 'unseen', '0', '', '', '')]


def test_publish_never_overwrites_a_different_result_unless_forced(tmp_path):
    run = fake_run(tmp_path / 'runs', 'r_seed1')
    assert collect.publish(run, tmp_path / 'results') == ''
    assert collect.publish(run, tmp_path / 'results') == ''            # the same result again: nothing to do
    other = fake_run(tmp_path / 'elsewhere', 'r_seed1', a1=0.9)
    assert 'different result' in collect.publish(other, tmp_path / 'results')
    assert json.loads((tmp_path / 'results/r_seed1/result.json').read_text())['methods']['neurodecipher']['A@1'] == 0.5
    assert collect.publish(other, tmp_path / 'results', force=True) == ''
    assert json.loads((tmp_path / 'results/r_seed1/result.json').read_text())['methods']['neurodecipher']['A@1'] == 0.9


def test_results_table_has_one_row_per_run_and_method(tmp_path):
    run = fake_run(tmp_path / 'runs', 'got_noisy_damage_x_seed1')
    collect.publish(run, tmp_path / 'results' / 'd27_sweep')
    rows = table.table(tmp_path / 'results', ['d27_sweep'])
    assert {(r['words_changed'], r['training_pairs']) for r in rows} == {(2 / 3, 2)}   # word 1 damaged, word 3 erased, word 0 intact
    assert [(r['method'], r['language'], r['noise'], r['known'], r['axis'], r['A@1_unseen'], r['code_version']) for r in rows] == [
        ('neurodecipher', 'gothic', 'noisy', 'old_norse', 'damage', 0.5, 'v1'), ('edit_distance', 'gothic', 'noisy', 'old_norse', 'damage', 0.5, 'v1')]


def test_status_counts_published_results_as_finished(tmp_path, monkeypatch):
    run = next(r for r in team.all_runs() if r['person'] == 'soham')
    monkeypatch.setattr(team, 'ROOT', tmp_path)
    assert team.finished(run) == ''
    fake_run(tmp_path / 'results' / run['sweep'], run['name'])
    assert team.finished(run) == 'results'


def test_queue_counts_the_pending_task_on_the_array_parent_record():
    # PACE-ICE, 2026-11-22: 50 tasks submitted as 1-246:5; `squeue -r` listed 49 and left out task 246, which sits on the parent record.
    tasks = '\n'.join(f'JobId={7244864 + i} ArrayJobId=7244863 ArrayTaskId={t} JobName=nd-d27-sweep UserId=vprakash48(3562765) '
                      f'JobState={"RUNNING" if i < 2 else "PENDING"} Reason=None' for i, t in enumerate(range(1, 242, 5)))
    text = (tasks + '\nJobId=7244863 ArrayJobId=7244863 ArrayTaskId=246 JobName=nd-d27-sweep UserId=vprakash48(3562765) JobState=PENDING '
            'Reason=Resources\nJobId=9 ArrayJobId=9 ArrayTaskId=0-3%2 JobName=nd-d27-sweep UserId=someoneelse(1) JobState=PENDING\n'
            'JobId=10 ArrayJobId=10 ArrayTaskId=7 JobName=nd-d27-sweep UserId=vprakash48(3562765) JobState=COMPLETED\n'
            'JobId=11 JobName=interactive UserId=vprakash48(3562765) JobState=RUNNING\n')
    n, queued = team.parse_scontrol(text, 'vprakash48')
    assert n == 51
    assert {t for _, t in queued} == set(range(1, 247, 5))
    assert team.array_ids('1-241:5,250%4') == list(range(1, 242, 5)) + [250]
    # Slurm's shortened form (PACE-ICE, 2026-11-23): stop rather than count part of the list and submit the rest again.
    for cut in ('281,286,291,296,301,306,311,316,321,326,331,336,341,346,351,...', '536-6...'):
        with pytest.raises(RuntimeError):
            team.array_ids(cut)
    # As printed later the same day: task 1 running on its own record, the parent holding the rest as a range. A task listed twice counts once.
    later = ('JobId=7244863 ArrayJobId=7244863 ArrayTaskId=6-246:5 JobName=nd-d27-sweep UserId=vprakash48(3562765) JobState=PENDING\n'
             'JobId=7244864 ArrayJobId=7244863 ArrayTaskId=1 JobName=nd-d27-sweep UserId=vprakash48(3562765) JobState=RUNNING\n'
             'JobId=7244865 ArrayJobId=7244863 ArrayTaskId=6 JobName=nd-d27-sweep UserId=vprakash48(3562765) JobState=PENDING\n')
    n, queued = team.parse_scontrol(later, 'vprakash48')
    assert n == 50 and {t for _, t in queued} == set(range(1, 247, 5))


def test_code_version_is_a_short_hash():
    version = wrj.code_version()
    assert version == 'unknown' or len(version.split('-')[0]) == 8


def test_rescore_replaces_an_old_edit_reference_once(tmp_path):
    run = fake_run(tmp_path / 'runs', 'got_noisy_damage_x_seed1')
    old = json.loads((run / 'result.json').read_text())
    del old['methods']['edit_distance']['distance']          # scored before D46, with a substitution costing 2
    (run / 'result.json').write_text(json.dumps(old))
    dest = tmp_path / 'results' / 'd27_sweep'
    assert rescore.rescore(run, dest).startswith('edit A@1')
    new = json.loads((dest / run.name / 'result.json').read_text())
    assert new['methods']['edit_distance']['distance'] == 'levenshtein' and 'edit_rescored' in new
    assert new['methods']['neurodecipher'] == old['methods']['neurodecipher']
    assert (run / 'edit_preds.tsv').read_text().splitlines()[0].split('\t')[0] == '0'
    assert rescore.rescore(run, dest) == 'already Levenshtein'


def test_rescore_catches_an_old_stub_that_collect_rebuilds(tmp_path):
    run = fake_run(tmp_path / 'runs', 'clean_seed1')
    (run / 'result.json').write_text(json.dumps({'seed': 1, 'seconds': 60}))   # fullscore_clean.sbatch before 2026-11-16
    assert rescore.needs_rescore(run)
    dest = tmp_path / 'results' / 'fullscore'
    assert rescore.rescore(run, dest).startswith('edit A@1')
    assert json.loads((run / 'result.json').read_text())['methods']['edit_distance']['distance'] == 'levenshtein'
    assert rescore.rescore(run, dest) == 'already Levenshtein'


def test_queue_reads_each_job_and_adds_the_squeue_tasks(monkeypatch):
    calls = []

    def fake_run(cmd, **kw):
        calls.append(cmd)
        assert kw['env']['SLURM_BITSTR_LEN'] == '0'
        if cmd[:2] == ['squeue', '-u']:
            out = '7245000\n7245279\n'
        elif cmd[0] == 'scontrol':
            assert len(cmd) == 5 and ',' not in cmd[-1]
            out = {'7245000': 'JobId=7245000 JobName=interactive UserId=tchang328(1) JobState=RUNNING\n',
                   '7245279': 'JobId=7245279 ArrayJobId=7245279 ArrayTaskId=5-240:5 JobName=nd-d27-sweep UserId=tchang328(1) JobState=PENDING\n'}[cmd[-1]]
        else:
            out = 'interactive|N/A\nnd-d27-sweep|0\n'
        return type('R', (), {'stdout': out, 'returncode': 0})()

    monkeypatch.setattr(team.shutil, 'which', lambda name: '/usr/bin/' + name)
    monkeypatch.setattr(team.subprocess, 'run', fake_run)
    monkeypatch.setenv('USER', 'tchang328')
    n, tasks = team.queue()
    assert {t for j, t in tasks if j == 'nd-d27-sweep'} == set(range(0, 241, 5)) and n == 49


def test_left_counts_the_runs_not_in_results(tmp_path, monkeypatch):
    runs = team.all_runs()
    run = next(r for r in runs if r['person'] == 'colin')
    monkeypatch.setattr(team, 'ROOT', tmp_path)
    assert team.left(runs, 'colin') == 149
    fake_run(tmp_path / 'runs' / run['sweep'], run['name'])
    assert team.left(runs, 'colin') == 149                     # finished but not in results/ yet
    fake_run(tmp_path / 'results' / run['sweep'], run['name'])
    assert team.left(runs, 'colin') == 148


def test_a_run_that_failed_three_times_is_not_submitted_again(tmp_path, monkeypatch):
    runs = [r for r in team.all_runs() if r['person'] == 'colin']
    run = next(r for r in runs if r['sweep'] == 'd27_sweep' and r['task'] >= 10)
    monkeypatch.setattr(team, 'ROOT', tmp_path)
    monkeypatch.setattr(team, 'queue', lambda: (0, set()))
    logs = tmp_path / 'runs' / 'slurm'
    logs.mkdir(parents=True)
    other = f"nd-d27-sweep_1_{run['task'] * 10 + 1}.out"            # a different task whose number starts with this one's
    for name in ('nd-d27-sweep_1_%d.out', 'nd-d27-sweep_2_%d.out', other):
        (logs / (name % run['task'] if '%' in name else name)).write_text('')
    assert len(team.tries(run)) == 2 and run in team.status(runs, 'colin')
    (logs / f"nd-d27-sweep_3_{run['task']}.out").write_text('')
    assert run not in team.status(runs, 'colin')
    assert team.left(runs, 'colin') == 149 and team.left(runs, 'colin', active=True) == 148


def test_a_rescored_result_of_the_pre_levenshtein_code_counts_as_a562d3c2():
    assert team.run_code({'code_version': '2a5f0c7c'}) == 'a562d3c2'
    assert team.run_code({'code_version': 'c0e01c23', 'edit_rescored': 'a562d3c2'}) == 'a562d3c2'
    assert team.run_code({'code_version': 'c0e01c23'}) == 'c0e01c23'          # not rescored: its edit-distance scores are the old ones
    assert team.run_code({}) == 'not recorded'
