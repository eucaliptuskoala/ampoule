"""Cross-check this specific baseline against its raw observations without Docker."""
import json
from math import isclose
from pathlib import Path
from statistics import median

root = Path(__file__).parent
rows = json.loads((root / 'samples.json').read_text())
summary = json.loads((root / 'report.json').read_text())['summary']
regular = [r for r in rows if r['scenario'] == 'all']
crashes = [r for r in rows if r['scenario'] == 'crash']
assert len(regular) == 20 and len(crashes) == 3 and len(rows) == 23
assert len({r['session_id'] for r in rows}) == 23
assert all(r['removed'] and not r['errors'] for r in rows)
assert all(r['orphan_at_2s'] for r in crashes)
assert summary['orphans_at_2s'] == 3 and summary['verified_removed'] == 23
assert all([r['settings']] == summary['settings'] for r in rows)
assert all([r['isolation']] == summary['isolation'] for r in regular)
m = [r['measurements'] for r in regular]
assert all(r['delay_exit'] == 0 and r['guard_exit'] == 124 for r in m)
data = {key: [r[key] for r in m] for key in m[0] if key.endswith('_ms')}
data['cpu_ns'] = [r['after']['cpu_ns'] - r['idle']['cpu_ns'] for r in regular]
for phase in ('idle', 'after'):
    data[phase + '_bytes'] = [r[phase]['memory_bytes'] for r in regular]

assert data.keys() == summary['metrics'].keys()
for key, values in data.items():
    v = sorted(values)
    # Inclusive linear interpolation for n=20 gives index 19 * 0.95 = 18.05.
    expected = dict(count=20, min=v[0], max=v[-1], mean=sum(v)/20,
                    median=(v[9]+v[10])/2, p95=v[18]*0.95+v[19]*0.05)
    assert all(isclose(summary['metrics'][key][k], value) for k, value in expected.items()), key

differences = [r['first_ms'] - r['warm_ms'] for r in m]
print('All nine metric groups verified. Faster repeats:', sum(d > 0 for d in differences))
print('Median paired difference (ms):', median(differences))
