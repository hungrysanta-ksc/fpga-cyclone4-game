# SPDX-License-Identifier: MIT
"""Audit actual 1427 packages, without promoting RTL lookalikes to supported boards."""
from collections import Counter, defaultdict
from pathlib import Path
from zipfile import ZipFile
import json
import re

from audit_boards1366 import PROBES, REPORT, folder, sha
from nes_cf68_pair_preflight import decode

BASE = PROBES/'nes-window1427'
RESULT = PROBES/'nes-window1428/rollout.json'
# Final fit directories only. Compare the actual decoded image, not the name.
UPDATES = {
    'bnd':'1408/band01', 'fk':'1409/fk02', 'm5a':'1409/m5a01',
    'b153':'1410/b15301', 'm5j':'1410/m5j01', 'cool':'1413/cool02',
    'mxr':'1413/mxr05', 'n19r':'1413/n19e', 'v26':'1413/v26c', 'm5f':'1413/w04',
    'axd':'1418/sync', 'v73':'1424/cv01', 'mn4':'1425/alien/tail02',
    'm36':'1426/astro/guard', 'jh':'1426/sai/visible', 'cs1':'1427/ready'
}


def flat(path):
    return re.sub(r'\s+', '', path.read_text(errors='replace'))


def routes(src):
    menu = flat(src/'nes_menu_diagnostic.c')
    names = re.search(r'boards\[\]="([^"]+)"', menu)[1].replace(r'\000', '\0')
    offsets = re.search(r'path_offset\[73\]=\{([\d,]+)\}', menu)[1].split(',')
    assert 'index=id-0x7c;' in menu and len(offsets)==73
    paths = defaultdict(list)
    for i, off in enumerate(offsets):
        paths[names[int(off):].split('\0')[0]].append(i+0x7c)
    # Fail closed if either effective gate changes. These are routes, not
    # confirmation of a qualifying ROM for every id in the table.
    bulk = flat(src/'nes_native165_bulk.inc')
    expr = bulk.split('boolhost=(',1)[1].split(')&&((op-',1)[0]
    fast = set()
    for gate in expr.replace('||(nes_board_id==','||nes_board_id==').rstrip(')').split('||'):
        run = re.fullmatch(r'\(unsigned\)\(nes_board_id-(0x[\da-f]+)\)<(\d+)u',gate)
        if run:
            start = int(run[1],16)
            fast.update(range(start,start+int(run[2])))
        else:
            fast.add(int(re.fullmatch(r'nes_board_id==(0x[\da-f]+)',gate)[1],16))
    assert '((op-0xd0u)<4u||(op-0xe0u)<2u||(op-0xe8u)<3u)' in bulk
    assert '((host?3u:4u)<<SPI_CR1_BR_Pos)' in bulk
    planner = flat(src/'nes_planner211.c')
    assert 'if((nes_board_id==0xa7||nes_board_id==0x81)&&!s->counts[3]&&!s->patch_count&&!backdrop_used){origin=(s->raster[0]>>5)&31;' in planner
    return paths,fast,{0xa7,0x81}


def inspect(tree):
    rtl = flat(tree/'rtl/nes.v')
    slot = rtl.split('assignnative_fill_slot=',1)[1].split(';',1)[0]
    service = flat(tree/'nes_rom_service.sv').split('assignnative_core_safe=',1)[1].split(';',1)[0]
    arb = flat(tree/'nes_native_arbiter165.sv')
    cart = flat(tree/'cart_nrom.sv')
    ppu = flat(tree/'rtl/ppu.sv')
    plane = flat(tree/'nes_native_planes165.sv')
    primary = 'native_owner[5:3]' in ppu and 'obj_attribute[10:8]' in plane
    kind = ('nt_ram_cs1' if 'nt_room1427' in slot else 'nt_hit' if 'bg_name_slot' in slot
            else 'nt_ram_mxr' if 'nt_room1370' in slot
            else 'nt_ram_conditional' if '!chr_mask[19]&&bg_room' in slot and '!mz_ext' in service
            else 'blank' if slot.startswith('div_cpu==3&&scanline_ppu>=242&&scanline_ppu<260&&')
            else 'review')
    alias = re.search(r"assignprg_aout=prg_ain<16'h2000\?(.+?[})]):",cart)
    ram_forms = ("{14'h700,prg_ain[10:0]}", "(25'h380000|prg_ain[10:0])",
                 "(25'h380000|{14'd0,prg_ain[10:0]})")
    checks = dict(
        cpu_ram_alias=bool(alias and alias[1] in ram_forms),
        arbiter='slot&&core_safe&&!core_request&&mem_ready' in arb,
        response_bound='if(!mem_response&&age>=6)fault<=1;' in arb,
        dma_excluded='!dma_aout_enable&&!apu_dma_request' in slot,
        idle_reader='!busy&&!cpu_need&&!ppu_need&&!prefetch_need' in service)
    return dict(primary_oam=primary,grant=kind,slot=slot,reader=service,
                cpu_ram_form=alias[1] if alias else None,
                cs1_patch_literal=ram_forms[0] in cart,preliminary_checks=checks)


def audit(mode):
    arm = BASE/'scroll'/mode/'link/src'
    paths,fast,vertical = routes(arm)
    data = {}
    archive = BASE/'handoff'/f'NES-1427-{mode.upper()}-SD-ROOT.zip'
    with ZipFile(archive) as package:
        hashes = json.loads(package.read('manifest.json'))['files']
        assert sha((arm/'obj-nes-100/firmware.stm').read_bytes()) == hashes['firmware.stm']
        assert sha(package.read('sd2snes/firmware.stm')) == hashes['firmware.stm']
        for fn,digest in sorted(hashes.items()):
            if not fn.startswith('nes-'):
                continue
            k = fn[4:-4]
            assert k in paths
            fit = PROBES/('nes-window'+UPDATES[k])/'fit' if k in UPDATES else folder(k,mode)
            image = package.read('sd2snes/'+fn)
            assert sha(image)==digest
            raw = decode(image)
            rbf = fit/'board.rbf'
            if rbf.exists():
                assert rbf.read_bytes()==raw, k
                match = 'rbf_bytes'
            else:
                assert k=='m4b'
                report = json.loads((REPORT/'nes-window1300.json').read_bytes())
                assert digest==report['programmer']['image_sha256'] and sha(raw)==report['programmer']['rbf_sha256']
                match = 'archived_digests_only'
            ids = set(paths[k])
            labels = lambda values: [f'{x:02x}' for x in sorted(values)]
            data[k] = dict(fit=fit.relative_to(PROBES).as_posix(),image_sha256=digest,
                           rbf_sha256=sha(raw),match=match,route_ids=labels(ids),
                           fast_spi=labels(ids & fast),y_origin=labels(ids & vertical),
                           **inspect(fit/'inputs'))
    assert len(data)==37
    summary = dict(grants=dict(Counter(v['grant'] for v in data.values())),
                   evidence=dict(Counter(v['match'] for v in data.values())),
                   route_ids=sum(len(r) for r in paths.values()),fast_ids=len(fast),
                   primary_images=[k for k,v in data.items() if v['primary_oam']],
                   blank_plus_fast_and_primary=[k for k,v in data.items()
                         if v['grant']=='blank' and v['primary_oam'] and v['fast_spi']],
                   signature_counts={n:sum(v['preliminary_checks'][n] for v in data.values())
                                     for n in data['cs1']['preliminary_checks']},
                   fast_images=[k for k,v in data.items() if v['fast_spi']],
                   vertical_images=[k for k,v in data.items() if v['y_origin']])
    return dict(summary=summary,boards=data)


if __name__=='__main__':
    result = {mode:audit(mode) for mode in ('debug','release')}
    assert result['debug']['summary']==result['release']['summary']
    result['limitations'] = [
        'Static gates on 1427 linked sources and retained fit inputs. No new simulation, fit or hardware timing.',
        'Route IDs include table entries that may have no matching ROM. Fast SPI covers D0-D3/E0-E1/E8-EA only.',
        'Y origin requires no raw lines, patches or reserved backdrop. Other profiles need independent scroll and wrap checks.',
        'Signatures do not establish CIRAM independence, CPU alias uniqueness, physical memory latency or safe DMC contention.'
    ]
    result['candidates'] = [
        'CS1 9b (CNROM), af (Color Dreams), 94 and ae (MMC1) already share ROM grants, primary OAM and fast host SPI. Replay Y placement alone with wrap, split, reset and restore fixtures before expanding.',
        'MN4 a7 has Y origin and primary OAM. Before changing NT grants, check all four routes including MMC3 with ROM contention. AXD and V73 also have primary OAM and fast SPI but need an independent CHR RAM versus ROM demand check.',
        'B153, BND, F7U and T48U use the same literal CPU RAM expression as CS1. Alternate spellings on other boards can be equivalent. Syntax alone is not an eligibility condition.'
    ]
    RESULT.parent.mkdir(exist_ok=True)
    RESULT.write_text(json.dumps(result,indent=2)+'\n')
    print(result['debug']['summary'])
