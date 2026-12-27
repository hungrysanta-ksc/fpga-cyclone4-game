# SPDX-License-Identifier: MIT
"""Cold linked-planner replay against retained PPU pins. No new RTL or CPU run."""
import argparse
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from hashlib import sha256
import json
from zlib import crc32

from check_tenchi1071 import inspect_plans
from plan_cart1106 import execute, fields
from prepare_boards1311 import PROBES
import picture_boards1364 as cs
import picture_boards1365 as mn
import play_boards1344 as ax
import picture_boards1362 as vrc
import test_boards1357 as band

from prepare_fps1430 import BASE, ARM
PIXELS = 256 * 224
ORIGINAL = {0x81, 0xa7}
EXPANDED = ORIGINAL | {0x94, 0x9b, 0xae, 0xaf, 0x97, 0x98, 0x9e, 0x82, 0x9d, 0xa4, 0xad, 0xb0}
# None of these recorded cases needs the compact row retry. Retain the
# other captures as negative controls for profile and geometry exclusions.
MOVED = {'dream', 'lion', 'ikari', 'chip', 'title', 'shen', 'gun', 'chip2',
         'hera17', 'argos', 'momo', 'dq271', 'air', 'contra'}


def samples():
    for key, game in {**cs.SCENES, 'title': 'dream'}.items():
        yield 'cs1', '1364/trial03/gameplay', 1329 if game in cs.mm.GAMES else 1343, key, game
    for key in mn.CASES:
        yield 'mn4', '1365/trial04', 1322, key, mn.mm.game(key)
    for key, game in ax.SCENES.items():
        yield 'axd', '1344/trial01', 1344, key, game
    for key in vrc.KEYS:
        folder = vrc.OUT / 'trial01'
        yield 'v47', '1362/trial01', vrc.source(folder, key)[1], key, vrc.SCENES.get(key, 'tmnt')
    for game in band.KEYS:
        yield 'bnd', '1357/trial01', 1357, band.scene(game), game


def capture(job):
    board, path, edition, key, game = job
    root = PROBES / ('nes-window' + path)
    module = {'cs1': cs, 'mn4': mn, 'axd': ax, 'v47': vrc, 'bnd': band}[board]
    name, crc = module.GAMES[game]
    chip, prg = module.CARTS[name][:2]
    if board == 'axd':
        # UxROM/AxROM captures carry CHR RAM in the original gameplay slot.
        state = (root / (key + '-gameplay.bin')).read_bytes()
        assert len(state) == 21264
        pattern = state[784:8976]
    else:
        rom = module.rom(game).read_bytes()
        assert crc32(rom) == crc
        pattern = rom[16 + (1 << prg):]
    assert pattern and not len(pattern) % 16
    pixels = bytearray()
    for row in (root / (key + '-pins.txt')).read_bytes().splitlines():
        _, _, y, x, color = row.split()
        x, y = int(x, 16) - 2, int(y, 16) - 8
        if 0 <= y < 224 and 0 <= x < 256:
            assert len(pixels) == y * 256 + x
            pixels.append(int(color, 16))
    assert len(pixels) == PIXELS
    parts = fields(key, OUT=root, edition=edition)
    return chip, parts, pattern, bytes(pixels)


def plan(root, mode, key, chip, parts, pattern, pixels):
    images = {}
    draw = inspect_plans({key: pixels}, pattern, explicit_alt=True, reconstructed=images)
    observed = {}

    def attach(k, m, writer, out, video):
        finish = draw(k, m, writer, out, video)

        def inspect(scroll, geometry):
            # Read the actual linked path marker. A zero Y hint still sets prev to 1.
            resident = m.layout['nes_resident211']
            for field in ('prev1429', 'bias1429'):
                observed[field] = m.u.mem_read(m.resident + resident[field], 1)[0]
            observed['scroll'] = scroll
            observed['map'] = bytes(m.u.mem_read(out + video['map'], 4096))
            return finish(scroll, geometry)

        return inspect

    result = execute(root, mode, key, parts, CARTS={'cart': (chip,)},
                     GAMES={key: ('cart', 0)}, inspect_frame=attach)
    assert result['valid'] and result['reconstructed_pixels'] == PIXELS, (key, result)
    return result, images[key], observed


def check(task):
    job, smoke = task
    board, path, edition, key, game = job
    chip, parts, pattern, pixels = capture(job)
    y = (parts[4][0] >> 5) & 31
    backdrop = sum(not (r >> 49) and ((r >> 36) & 255) in (0, 16, 20) for r in parts[4])
    row = dict(board=board, chip=f'{chip:02x}', source='nes-window' + path, edition=edition, scene=key,
               game=game, coarse_y=y, exceptions=len(parts[3]), raw_lines=len(parts[7]) // 256,
               backdrop_lines=backdrop, pins_sha256=sha256(pixels).hexdigest())
    for label, root in [('1429', BASE)] + ([] if smoke else [('1430', ARM)]):
        ref, image, actual = plan(root, 'debug', key, chip, parts, pattern, pixels)
        assert (ref, image, actual) == plan(root, 'release', key, chip, parts, pattern, pixels), job
        assert actual['prev1429'] in (0, y + 1)
        placed = bool(actual['prev1429'])
        ids = ORIGINAL if label == '1429' else EXPANDED
        expected = chip in ids and not (parts[3] or parts[7] or backdrop)
        assert placed == expected, (job, label, placed, expected)
        # The f310 reference has a pre-existing discrepancy. Compare every
        # color below, including those pixels, rather than accepting a count.
        assert ref['reconstructed_mismatches'] == (66 if key == 'f310' else 0), (job, ref)
        row[label] = dict(ref, placed=placed, image_sha256=sha256(image).hexdigest(),
                          map_sha256=sha256(actual['map']).hexdigest())
        if label == '1429':
            old, old_image = actual, image
            continue
        assert image == old_image, job
        assert not old['prev1429'] or placed, job
        row['newly_eligible'] = placed and not old['prev1429']
        assert row['newly_eligible'] == (key in MOVED), job
        assert actual['bias1429'] == ((-y & 31) if row['newly_eligible'] else 0)
        delta = 8 * ((y + actual['bias1429']) & 31) if row['newly_eligible'] else 0
        assert all(x0 == x1 and (v0 + delta) % 1024 == v1
                   for (x0, v0), (x1, v1) in zip(old['scroll'], actual['scroll'], strict=True)), job
        row['map_bytes_changed'] = sum(a != b for a, b in zip(old['map'], actual['map'], strict=True))
        assert bool(row['map_bytes_changed']) == bool(delta), job
    print(board, key, row['chip'], y, row.get('newly_eligible', 'baseline'), flush=True)
    return row


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--smoke', action='store_true', help='1429 only, no report written')
    args = parser.parse_args()
    with ProcessPoolExecutor(3) as pool:
        rows = list(pool.map(check, [(job, args.smoke) for job in samples()]))
    new = [r for r in rows if r.get('newly_eligible')]
    summary = dict(scenes=len(rows), pixels_per_link=len(rows) * PIXELS,
                   boards=Counter(r['board'] for r in rows), chips=Counter(r['chip'] for r in rows),
                   scenes_with_exceptions=sum(bool(r['exceptions']) for r in rows),
                   scenes_with_raw=sum(bool(r['raw_lines']) for r in rows),
                   scenes_with_backdrop=sum(bool(r['backdrop_lines']) for r in rows),
                   pin_mismatches_per_link=sum(r['1429']['reconstructed_mismatches'] for r in rows))
    if not args.smoke:
        assert {r['scene'] for r in new} == MOVED
        seen = {int(r['chip'], 16) for r in new}
        summary.update(newly_eligible=len(new), newly_eligible_chips=Counter(r['chip'] for r in new),
                       newly_eligible_y=Counter(r['coarse_y'] for r in new),
                       expanded_chips_without_positive_sample=[f'{v:02x}' for v in sorted(EXPANDED - ORIGINAL - seen)],
                       changed_maps=sum(bool(r['map_bytes_changed']) for r in rows),
                       changed_pixels=0)
        report = dict(scope='Cold planner, debug and release. Raw lines use captured NES pixels. '
                            'Map byte differences are in RAM, not SPI traffic. No timing or bank history.',
                      summary=summary, scenes=rows)
        (ARM / 'scenes.json').write_text(json.dumps(report, indent=2) + '\n')
    print(json.dumps(summary), flush=True)


if __name__ == '__main__':
    main()
