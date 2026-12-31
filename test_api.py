"""Differential tests and repeatable end-to-end timings."""
import rattle_flexpolyline as api
from random import Random

import flexpolyline as upstream

SIZES = (8, 100000)
native = api.encode


def inputs(n):
    rng = Random(7)
    data = [(rng.uniform(-90, 90), rng.uniform(-180, 180), rng.uniform(-100, 8000)) for _ in range(n)]
    return data, 5, 2, 1


def reference(*args):
    return upstream.encode(*args)


def specialized(coordinates, precision=5, third_dim=0, third_dim_precision=0):
    buf = bytearray()
    alphabet = b'ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-_'

    def emit(x):
        while x > 31:
            buf.append(alphabet[32 + x % 32])
            x >>= 5
        buf.append(alphabet[x])

    emit(1)
    emit(third_dim_precision * 128 + third_dim * 16 + precision)
    width = 3 if third_dim else 2
    scales = [10**precision, 10**precision, 10**third_dim_precision]
    prev = [0] * width
    for point in coordinates:

        for k in range(width):
            z = point[k] * scales[k]
            value = round(z)
            change = value - prev[k]
            emit(2*change if change >= 0 else -2*change-1)
            prev[k] = value
    return buf.decode('ascii')


def checks():
    for precision in (0, 1, 5, 7):
        for dim in (0, 1, 2, 3, 6, 7):
            args = (precision, dim, 1)
            rows = [(-0.5, 1.5), (0.0, -0.0), (-2.5, 2.5), (90.0, 180.0),
                    (-90.0, -180.0), (0.000005, -0.000015), (-0.49999999999999994, 0.0)]
            if dim:
                rows = [(x, y, 0.25-i) for i, (x, y) in enumerate(rows)]
            for data in ([], rows[:1], rows * 2):
                assert native(data, *args) == specialized(data, *args) == reference(data, *args)
    for args in [([], -1), ([], 8), ([(1,)],), ([(1, 2, 3)],), ([(float('nan'), 0)],),
                 ([(0, float('inf'))],), ([(0, 10000001)],), ([(0, 0)]*250001,), ([], 5, 4), ([], 5, 5), ([], 5, 3, 8), ([(1, 2)], 5, 1)]:
        try:
            native(*args)
        except ValueError:
            continue
        raise AssertionError('invalid input accepted')


import hashlib
import json
from pathlib import Path
import platform
import re
from statistics import median
import subprocess
import sys
import tempfile
from time import perf_counter_ns


def rust_runner(directory):
    src = Path(__file__).with_name('main.rt').read_text()
    rs = Path(directory) / 'main.rs'
    exe = Path(directory) / 'worker'
    rs.write_text('\n'.join(line for line in src.splitlines()
                            if not re.match(r'\s*(#!\[dialect\(|#\[total\]|ensures \{)', line)) + '\n')
    subprocess.run(['rustc', '--edition=2021', '-C', 'opt-level=3',
                    '-C', 'target-feature=+avx2', str(rs), '-o', str(exe)], check=True)

    def invoke(payload):
        run = subprocess.run([str(exe)], input=payload, capture_output=True, timeout=60)
        if run.returncode == 2:
            raise ValueError('Invalid request')
        run.check_returncode()
        return run.stdout
    return invoke


def exercise(timed):
    if not __debug__:
        raise RuntimeError('Run without -O to keep assertions enabled')
    normal = api._execute
    report = {'python': platform.python_version(), 'platform': platform.system(),
              'machine': platform.machine(), 'rustc': subprocess.check_output(
                  ['rustc', '--version'], text=True).strip(), 'cases': []}
    with tempfile.TemporaryDirectory() as tmp:
        rust = rust_runner(tmp)
        try:
            for engine in (rust, normal):
                api._execute = engine
                checks()
                for b in (b'', b'\xff', b'\xff'*13):
                    try:
                        engine(b)
                    except ValueError:
                        continue
                    raise AssertionError('corrupt request accepted')
            for n in SIZES:
                data = inputs(n)
                want = reference(*data)
                calls = {'upstream': reference, 'python': specialized,
                         'rust': native, 'rattle': native}

                def run(key):
                    api._execute = rust if key == 'rust' else normal
                    fn = calls[key]
                    start = perf_counter_ns()
                    got = fn(*data)
                    elapsed = perf_counter_ns() - start
                    assert got == want, (n, key)
                    return elapsed

                for key in calls:
                    run(key)
                if not timed:
                    continue
                samples = {k: [] for k in calls}
                # Two rounds, two independent four-sample blocks per round.
                sequences = ('0132', '1203', '2310', '3021')
                for order in (sequences, sequences[::-1], sequences[::-1], sequences):
                    for sequence in order:
                        for i in sequence:
                            key = tuple(calls)[int(i)]
                            samples[key].append(run(key))
                med = {k: round(median(s)/1e6, 4) for k, s in samples.items()}
                baseline, worker = [], []
                for block in range(0, 16, 4):
                    t = {k: median(v[block:block+4]) for k, v in samples.items()}
                    baseline.append(min(t['python'], t['upstream']))
                    worker.append(t['rattle'])
                ratio = min(x/y for x, y in zip(baseline, worker))
                saved = min(x-y for x, y in zip(baseline, worker))
                report['cases'].append({
                    'size': n, 'ns': samples, 'medians_ms': med,
                    'output_sha256': hashlib.sha256(repr(want).encode()).hexdigest(),
                    'block_min_ratio': ratio, 'block_min_saved_ms': saved/1e6,
                    'pass': ratio >= 2 and saved >= 10_000_000})
        finally:
            api._execute = normal
    if timed:
        print(json.dumps(report))
    else:
        print('Both workers matched the reference and passed the edge cases.')


if __name__ == '__main__':
    exercise('--bench' in sys.argv)
