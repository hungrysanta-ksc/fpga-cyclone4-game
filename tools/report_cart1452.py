# SPDX-License-Identifier: MIT
"""Validate the linked builds against the recorded 1452 replay evidence."""
import json
from hashlib import sha256

from prepare_cart1452 import OUT, ARM, MODES


def read(stem):
    return json.loads((OUT / (stem + '.json')).read_bytes())


def battle(scene, mode, profile):
    prefix = scene + '-' if scene in ('loop', 'old') else ''
    data = read(f'hit/{prefix}{profile}-{mode}')
    e = data if prefix else data[scene]
    r = e['report']
    assert len(e['events']) == len(r['trace']) == r['frames']
    trace = r['trace'][-8 if scene == 'loop' else 2:]
    late = [v[-1] for x in e['events'] for v in x['late']]
    assert late and not any(late)
    return dict(pixels=r['pixels_sha256'], warm=len(trace),
                map_bytes=sum(x[0] for x in trace), columns=sum(x[2] for x in trace),
                e1_bytes=sum(x[3] for x in trace), dirty_rows=sum(x[4] for x in trace),
                delayed_boundary_checks=len(late))


def verify():
    assert ARM.name == 'column'
    survey = read('survey')
    assert survey['fixed_all_dirty'] == ['jbk'] and survey['images'] == 41
    summary = {k: survey[k] for k in ('images', 'writable_images', 'writable_ids', 'fixed_all_dirty')}
    retention = read('retention')
    assert retention['count_enable'] == 8192
    for board in ('m191', 'sh2u'):
        data = retention[board]
        assert data['beta']['sha256'] == data['column']['sha256']
        assert max(data['column']['uploads'][2:]) < min(data['beta']['uploads'][2:])
    guards = (OUT / 'jbr/guards.log').read_text().splitlines()
    for test in ('receipt', 'boot trial02', 'JBK 2.625/5.25 MHz SPI, 16 phases',
                 'JBR 2.625/5.25 MHz SPI, 16 phases'):
        assert 'PASS ' + test in guards
    rx = read('receiver/rtl01/result')
    program = bytes.fromhex((OUT / 'jbr/fit02/inputs/sink-program.hex').read_text())
    assert sha256(program).hexdigest() == rx['program_sha256']
    cases = rx['cases']
    assert len(cases) == 14 and cases['dense']['image_sha256'] == cases['strip']['image_sha256']
    lag = {}
    for prefix in ('', 'mixed-', 'ladder-', 'reentry-'):
        d = read('lag-tests/equivalent-beta-vs-' + prefix + 'column-comparison')
        assert d['profile'] == 'column' and d['versions']['candidate'] == d['versions']['second']
        lag[prefix.rstrip('-') or 'room'] = {k: d[k] for k in ('line_checks', 'guards', 'pin_frames')}

    hit = {}
    for scene in ('real', 'clean', 'switch', 'old', 'loop'):
        modes = [{name: battle(scene, mode, name) for name in ('beta', 'final', 'column')}
                 for mode in MODES]
        assert len(modes) == 2 and modes[0] == modes[1]
        rows = hit[scene] = modes[0]
        assert len({x['pixels'] for x in rows.values()}) == 1
        assert rows['column']['map_bytes'] <= rows['beta']['map_bytes']
    assert [x['map_bytes'] for x in hit['real'].values()] == [14936, 5382, 1344]
    sequence = read('hit/column-debug')['real']['phases_nmi']
    assert sequence == [919, 919, 907, 907, 911, 911, 915, 915, 919, 919]

    route = read('town/route')
    assert route['frames'] == 440 and route['active_scroll_frames'] == 15 and not route['chr_writes']
    geometry = read('town/geometry')
    assert [x['fine_x'] for x in geometry] == [7, 6, 5, 4]
    assert all(x['pixels'] == 57344 and x['differences'] == 0 for x in geometry)
    dirty = read('town/column-dirty')
    assert len({dirty[m + '-' + p]['sha'] for m in MODES for p in ('all', 'page')}) == 1
    assert dirty['release-page']['tiles'][2:] == [1, 24, 24, 1, 24, 24]
    town = {}
    for test in ('ref', 'move', 'columns-ref', 'columns-move'):
        data = read('town/column-' + test)
        assert len({v['pixels_sha256'] for v in data.values()}) == 1
        totals = town[test] = {}
        for variant in ('baseline', 'changed'):
            row = data['release-' + variant]
            assert row == data['debug-' + variant]
            traffic = row['traffic'][2:]
            assert len(traffic) == row['frames'] - 2
            sums = {k: round(sum(t[k] for t in traffic), 4) for k in traffic[0]}
            totals[variant] = dict(warm=len(traffic), pixels=row['pixels_sha256'],
                                   map_bytes=row['warm_map_bytes'], traffic=sums)
        if test.startswith('columns'):
            assert totals['changed']['map_bytes'] < totals['baseline']['map_bytes']
    assert [x['traffic']['tiles'] for x in town['move'].values()] == [412, 14]
    return dict(survey=summary, rtl_guards=guards, receiver=list(cases),
                receiver_sha256=rx['program_sha256'], lag=lag, hit=hit, hit_nmi=sequence,
                town=town, geometry=geometry, alias=dirty, path_frames=route['frames'],
                path_chr_writes=route['chr_writes'], wire_time_is_physical_fps=False)


if __name__ == '__main__':
    print(verify()['town']['move'])
