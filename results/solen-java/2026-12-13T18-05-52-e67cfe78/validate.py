"""Recalculate the Solen build summary without Docker or the benchmark engine."""
import json
from math import isclose
from pathlib import Path
from statistics import median

root = Path(__file__).parent
rows = json.loads((root / 'samples.json').read_text())
report = json.loads((root / 'report.json').read_text())
assert report['config']['workload'] == 'solen-java'
assert len(rows) == len({row['session_id'] for row in rows}) == 20
assert all(row['removed'] and not row['errors'] and row['scenario'] == 'build' for row in rows)
times = [row['measurements'] for row in rows]
data = {key: [t[key] for t in times] for key in times[0]}
data['cpu_ns'] = [r['after']['cpu_ns'] - r['idle']['cpu_ns'] for r in rows]
for phase in ('idle', 'after'):
    data[phase + '_bytes'] = [r[phase]['memory_bytes'] for r in rows]

metrics = report['summary']['metrics']
assert data.keys() == metrics.keys()
for key, values in data.items():
    v = sorted(values)
    expected = dict(count=20, min=v[0], max=v[-1], mean=sum(v)/20,
                    median=(v[9]+v[10])/2, p95=v[18]*0.95+v[19]*0.05)
    assert all(isclose(metrics[key][k], value) for k, value in expected.items()), key

for stage in ('gradle', 'jar'):
    delta = [t[f'first_{stage}_ms'] - t[f'repeat_{stage}_ms'] for t in times]
    print(stage, 'faster repeats', sum(d > 0 for d in delta), 'median paired difference (ms)', median(delta))
