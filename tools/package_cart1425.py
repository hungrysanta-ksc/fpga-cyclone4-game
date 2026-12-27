# SPDX-License-Identifier: MIT
"""Replay and package the three changed nes9 images. Requires local probes."""
import json
import re
import sys
from zipfile import ZipFile, ZIP_DEFLATED
from arm_cart1425 import BASE, ARM, OUT, PREV, REPO
from check_cart1425 import AFFECTED, FIRMWARE
from package_boards1311 import decode, sha
from movie_cart1425 import consume, stack_probe
from compare_cart120 import render
from intro_cart1425 import report, demand, CARTS, CRC, SPLIT, rom
from plan_cart1106 import fields, execute
from sai_cart1425 import TRIAL
from saitest_cart1425 import analyse, control
import alien_cart1425 as mn

TRIALS = {'m36': OUT/'astro/overlay', 'mn4': mn.SELECTED.parent, 'jh': OUT/'sai'/TRIAL}
PRIMARY = OUT/'intro/primary'
INTRO = OUT/'intro/overlay'
HANDOFF = OUT/'handoff'
MODES = ('debug', 'release')


def load(path):
    return json.loads(path.read_bytes())


def simulation(path, mark):
    lines = path.read_text(errors='replace').splitlines()
    assert any('# Errors: 0,' in line for line in lines), path
    assert not any('** Fatal:' in line or '** Error:' in line for line in lines), path
    return next(line[2:] for line in lines if line.startswith('# '+mark))


def outputs(tree, source, key, edition, chip):
    # Use the fitted sink, actual linked packets, and three generations.
    # Tile bytes in this service fixture are synthetic. The separate
    # pixel comparison reconstructs them from the cartridge CHR ROM.
    return consume(source, edition, [key]*3, TRIALS[tree]/tree, chip, OUT/'consumer'/key)


def gap(arm, mode, tree, key, stamp, chip):
    # A missed capture does not enter the SPI queue. Verify that an idle
    # period and a jump in input generations do not terminate linked RUN.
    from wire_nes_hybrid1275 import Wire, Machine, palette
    from wire_galaga1304 import Delayed
    from plan_cart1106 import fields, blocks
    layout = Machine(arm/mode/'link/src', palette(),
                     buffers=(0x20008000,0x2000c000,0x20011000,0x20014000)).layout
    run = Wire(arm,mode,layout)
    run.unmetered = True
    run.start()
    run.peer = Delayed()
    run.uc.mem_write(run.symbols['nes_board_id'], bytes([chip]))
    data = fields(key, OUT=tree, edition=stamp)
    run.play(7, blocks(data, generation=7))
    n = len(run.calls)
    for _ in range(355):
        assert run.call('nes_runtime165_step',[run.runtime])
    polls = run.calls[n:].count(0xd0)
    assert polls >= 355 and len(run.calls)-n == polls
    run.play(363, blocks(data, generation=363))
    assert run.peer.active_gen == 363 and run.peer.sent == run.peer.retired
    return dict(empty_d0=polls, after_generation=363, packets=run.peer.sent)


def intro(key):
    assert all((INTRO/'m36'/f.relative_to(TRIALS['m36']/'m36')).read_bytes() == f.read_bytes()
               for f in (TRIALS['m36']/'m36').rglob('*') if f.is_file())
    picture = report(key, 'overlay', ARM)
    assert picture['status'] == 'match' and picture['objects'] == 73
    assert all(s['reconstructed_pixels'] == 57344 and s['reconstructed_mismatches'] == 0
               for s in picture['plans'].values())
    return dict(oam_estimate=demand(key), nmi=180, picture=picture,
                idle_test={mode: gap(ARM, mode, INTRO, key, 1425, 0x7c) for mode in MODES},
                consumer=outputs('m36', INTRO, key, 1425, 0x7c))


def play(game):
    key = game+'1200'
    log = simulation(PRIMARY/(key+'-vsim.log'), 'PASS SAVE STOP cold LOAD 64 fetches 61440 pixels')
    slot = (PRIMARY/(key+'-gameplay.bin')).read_bytes()
    assert len(slot) == 21264 and slot == (PREV/'sim01'/(key+'-gameplay.bin')).read_bytes()
    cap = simulation(INTRO/('replay-1425-'+key+'-vsim.log'), 'CAPTURE pins')
    assert 'valid=1 errors=0000000 patcherr=00' in cap
    prior = simulation(PRIMARY/('replay-1425-'+key+'-vsim.log'), 'CAPTURE pins')
    assert 'valid=0' in prior and 'patcherr=08' in prior
    interim = simulation(OUT/'intro/sprite'/('replay-1425-'+key+'-vsim.log'), 'CAPTURE pins')
    assert 'groups=32' in interim
    if game=='astro':
        assert 'valid=0 errors=0000800' in interim
    assert (INTRO/(key+'-pins.txt')).read_bytes()==(PRIMARY/(key+'-pins.txt')).read_bytes()
    p = render(INTRO, key, 1425, ARM, CARTS, ('m36', CRC[game]), rom(game).read_bytes()[16+524288:])
    print(key, p, flush=True)
    assert p['status'] in ('match', 'reference_diff')
    assert all(plan['reconstructed_pixels']==57344 and not plan['reconstructed_mismatches']
               for plan in p['plans'].values())
    # Changing the OBJ left edge on a single row must fail closed.
    records = fields(key, OUT=INTRO, edition=1425)
    rows = [i for i, v in enumerate(records[4]) if v>>36&255==0x14]
    assert rows and p['status']=='match'
    records[4][rows[0]] ^= 1<<38
    for mode in MODES:
        bad = execute(ARM,mode,key,records,CARTS=CARTS,GAMES={key: ('m36',CRC[game])})
        assert not bad['valid'] and bad['error']==3
    return dict(nmi=1200, slot_identical=True, replay=log, original=prior,
                before_skipping_hidden_bg=interim, capture=cap, picture=p,
                sprite_only=len(rows), inconsistent_clip_rejected=True)


def must_reject(root, mode, key, data, game):
    try:
        execute(root, mode, key, data, CARTS=CARTS, GAMES={key: ('m36', CRC[game])})
    except AssertionError as failure:
        label, packet, state, error = failure.args[0]
        assert label==key and state==5 and error==bytes([34])
        return dict(packet=packet, state=state, error=error[0])
    raise AssertionError('Expected receiver error 34')


def capacity():
    # Synthesize a full directory, keep a non-monochrome real raster and
    # six raw rows active, then try adding one more distinct address.
    data = fields('alien947', OUT=mn.OUT, edition='selected')
    data[2],data[3] = [],[]
    table = {}
    for mode in MODES:
        for n in (768,769):
            data[0] = [(v&0xc000)|(i%n) for i,v in enumerate(data[0])]
            if n == 768:
                report = execute(ARM, mode, 'limit', data, CARTS=CARTS, GAMES={'limit':('m36',CRC['astro'])})
                assert report['valid']==1 and report['plans']>512
                table[mode] = dict(accepted=report)
            else:
                table[mode]['overflow'] = must_reject(ARM,mode,'limit',data,'astro')
    assert table['debug']==table['release']
    return table


def split(game):
    key = game+'split'
    simulation(PRIMARY/(key+'-vsim.log'), 'PASS pin capture')
    p = render(INTRO, key, 1425, ARM, CARTS, ('m36', CRC[game]), rom(game).read_bytes()[16+524288:])
    print(key, p, flush=True)
    assert p['status'] in ('match', 'reference_diff')
    assert all(plan['reconstructed_pixels'] == 57344 and not plan['reconstructed_mismatches']
               for plan in p['plans'].values())
    data = fields(key, OUT=INTRO, edition=1425)
    bg = {v&16383 for v in data[0]}
    obj = {(v&8191)|((v>>49)<<13) for v in data[2]}
    assert not data[3] and len(bg|obj)=={'astro':681, 'dx':733}[game]
    before = {m: must_reject(BASE, m, key, data, game) for m in MODES}
    return dict(nmi=SPLIT[game], picture=p, bg=len(bg), obj=len(obj), unique=len(bg|obj),
                palette_colors=len(set(data[5])), original=before)


def transition(game):
    # Move forward to the title's active IRQ splits and to the saved game,
    # then return to each state using the opposite VRAM bank.
    keys = [game, game+'split', game+'1200'] * 2
    result = consume(INTRO, 1425, keys, TRIALS['m36']/'m36', 0x7c, OUT/'transitions'/game)
    result['stack_sample'] = stack_probe(INTRO,keys)
    return result


def phase():
    folder = TRIALS['jh']
    summary = analyse()
    log = folder/'phase-vsim.log'
    simulation(log, 'PASS JH OAM phase guard 10 schedules')
    results = [dict((k, int(v)) for k, v in re.findall(r'(\w+)=(\d+)', line))
               for line in log.read_text().splitlines() if line.startswith('# JH stride=')]
    assert len(results) == 10
    from saiscene_cart1425 import counts
    from package_cart1113 import compare_picture
    import shutil
    (folder/'following').mkdir(exist_ok=True)
    comparisons = {}
    for field in range(805,808):
        simulation(folder/f'sai{field}-vsim.log', 'PASS pin capture')
        # Take the next NMI snapshot. The screenshot at the endFrame
        # callback carries a one-frame lag relative to the OAM sample.
        key = 'sai'+str(field)
        shutil.copyfile(OUT/'sai'/f'field{field+1}/sai.png', folder/'following'/(key+'.png'))
        n, diff = compare_picture(folder, key)
        assert n == 57344 and not diff
        comparisons[field+1] = n
    observed = counts()
    return dict(source=summary, schedules=results, actual_fetch_counts=observed,
                matched_ppu_pixels=comparisons, spartan=control())


def verify_boards():
    updates, checks = {}, {}
    for tree, folder in TRIALS.items():
        item = 'nes-'+tree+'.bi3'
        blob = (folder/item).read_bytes()
        result = load(folder/'verified.json')
        raw = (folder/'fit/board.rbf').read_bytes()
        assert sha(blob) == result['image_sha256'] and decode(blob) == raw
        assert result['rbf_sha256'] == sha(raw)
        assert result['min_slack_ns'] >= 0 and result['STA_checks'] == 57
        updates[item] = blob
        checks[tree] = result
    return updates, checks


def archive(mode, updates):
    name = f'NES-1425-{mode.upper()}-SD-ROOT.zip'
    with ZipFile(PREV/'handoff'/name.replace('1425', '1424')) as src:
        data = {k[8:]: src.read(k) for k in src.namelist() if k.startswith('sd2snes/')}
        prior = json.loads(src.read('manifest.json'))['files']
        assert prior == {n: sha(d) for n, d in data.items()}
    data.update(updates)
    fw = (ARM/mode/FIRMWARE).read_bytes()
    assert len(fw) <= 212992
    if mode == 'debug':
        assert b'debug1425' in fw and b'DEBUG1425' in fw
    data['firmware.stm'] = fw
    hashes = {n: sha(d) for n, d in data.items()}
    assert prior.keys() == hashes.keys() and sum(n.startswith('nes-') for n in hashes) == 37
    assert {n for n in hashes if hashes[n] != prior[n]} == set(updates) | {'firmware.stm'}
    if mode == 'release':
        with ZipFile(HANDOFF/name.replace('RELEASE','DEBUG')) as z:
            debug = json.loads(z.read('manifest.json'))['files']
        assert {n for n in hashes if hashes[n] != debug[n]} == {'firmware.stm','nes-chrram.bi3'}
    note = ('디버그판은 60초에 자동 종료됩니다. 종료 후 debug1425 로그 네 개를 확인하세요.'
            if mode == 'debug' else '배포판에는 60초 제한과 진단 로그 기록이 없습니다.')
    guide = f"""NES 1425 {mode}
{note}
세이브를 백업하고 한 판본의 sd2snes 폴더를 SD 루트에 덮어쓰세요.
아스트로 닌자맨과 DX는 입력 없이 첫 로고와 다음 화면을 기다렸다가 게임에 진입하세요.
에일리언 신드롬은 첫 스테이지에서 이동과 사격 중 배경 갱신을 확인하세요.
서유기 월드 2는 첫 적에게 맞은 직후 캐릭터가 보였다 사라지는지 확인하세요.
L+R로 메뉴를 열어 빈 슬롯에 SAVE STATE를 실행하세요. 이동 후 LOAD STATE로 복귀하세요.
EXIT TO MENU로 나간 후 같은 게임을 다시 선택하고 저장한 슬롯을 불러오세요.
"""
    with ZipFile(HANDOFF/name, 'w', ZIP_DEFLATED, compresslevel=9) as z:
        for n, blob in data.items():
            z.writestr('sd2snes/'+n, blob)
        z.writestr('manifest.json', json.dumps(dict(edition=1425, profile=mode, files=hashes), indent=2))
        z.writestr('README-KO.txt', guide.replace('\n','\r\n').encode('utf-8-sig'))
    with ZipFile(HANDOFF/name) as z:
        assert z.testzip() is None and len(z.namelist()) == len(data)+2
        for n, blob in data.items():
            assert z.read('sd2snes/'+n) == blob
    return name, sha((HANDOFF/name).read_bytes())


def package():
    arm = load(ARM/'verified.json')
    assert set(arm) == set(AFFECTED)
    assert all(v['debug_and_release'] and v['return_to_menu'] for v in arm.values())
    old = simulation(OUT/'astro/old02/astro-vsim.log', 'PASS reset vector')
    assert 'Frames=8 ' in old
    info = dict(edition=1425, baseline=1424, arm=arm, capacity=capacity(), m36_reset_1424=old,
                mmc3_trace=load(OUT/'astro/irq/result.json'), jh=phase())
    for game in ('astro','dx'):
        info[game] = dict(intro=intro(game), split=split(game), gameplay=play(game),
                          transitions=transition(game))
    info['alien'] = mn.verify()
    info['alien']['consumer'] = outputs('mn4', mn.OUT, 'alien947', 'selected', 0x9e)
    updates, info['boards'] = verify_boards()
    HANDOFF.mkdir(exist_ok=True)
    hashes = dict(archive(mode, updates) for mode in MODES)
    info['archives'] = hashes
    (HANDOFF/'SHA256.txt').write_text(''.join(f'{h}  {n}\n' for n,h in hashes.items()))
    (REPO/'analysis/nes-cart1425.json').write_bytes((json.dumps(info, indent=2)+'\n').encode())
    print(hashes)


if __name__ == '__main__':
    if len(sys.argv) > 1:
        for key in sys.argv[1:]:
            print(intro(key), flush=True)
    else:
        package()
