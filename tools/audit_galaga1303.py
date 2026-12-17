from stage_nes_slots1303 import ROOT,prior
import hashlib,json,zipfile
from nes_cf68_pair_preflight import decode

def audit():
    def h(x):return hashlib.sha256(x).hexdigest()
    matched={}
    for rbf in ROOT.parent.glob('nes-*/*/board.rbf'):
        inp=rbf.parent/'inputs'
        comp=inp/'nes_native_compact181.sv'
        if not comp.exists():continue
        matched[h(rbf.read_bytes())]=inp
    m4b=ROOT.parent/'nes-window1300'
    assert h((m4b/'image/board.sof').read_bytes())==h((m4b/'fit01/output_files/board.sof').read_bytes())
    matched[h((m4b/'image/board.rbf').read_bytes())]=m4b/'fit01/inputs'
    result={}
    with zipfile.ZipFile(prior.ROOT/'handoff/NES-1302-DEBUG-SD-ROOT.zip') as z:
        for n in z.namelist():
            if not n.startswith('sd2snes/nes-') or not n.endswith('.bi3'):continue
            name=n.removeprefix('sd2snes/nes-').removesuffix('.bi3')
            image=z.read(n)
            sha=h(decode(image))
            src=matched.get(sha)
            entry=result[name]=dict(board=h(image),owner=None)
            if src:
                text=(src/'nes_native_compact181.sv').read_text()
                ppu=(src/'rtl/ppu.sv').read_text()
                entry.update(sink_sha256=h((src/'sink-program.hex').read_bytes()),inputs=src.relative_to(ROOT.parent).as_posix(),owner='native_owner' in ppu and 'rank_valid[owner]' in text)
    assert len(result)==68 and all(v['owner'] is not None for v in result.values())
    assert sorted(k for k,v in result.items() if v['owner'])==['m4lv','m4sv']
    assert len({v['sink_sha256'] for v in result.values()})==4
    assert [k for k,v in result.items() if v['sink_sha256']==result['m4b']['sink_sha256']]==['m4b']
    for k,v in result.items():
        v['owner_1303']=v['owner'] or k=='nr0'
        v['spi_hz']=5250000 if k=='m4b' else 2625000
    with zipfile.ZipFile(prior.ROOT/'handoff/NES-1302-RELEASE-SD-ROOT.zip') as z:
        for name,v in result.items():
            image=z.read('sd2snes/nes-'+name+'.bi3')
            if h(image)==v['board']:continue
            src=matched[h(decode(image))]
            v.update(release_board=h(image),release_inputs=src.relative_to(ROOT.parent).as_posix())
            assert v['owner']==('native_owner' in (src/'rtl/ppu.sv').read_text() and 'rank_valid[owner]' in (src/'nes_native_compact181.sv').read_text())
            v['release_sink_sha256']=h((src/'sink-program.hex').read_bytes())
            assert v['release_sink_sha256']!=result['m4b']['sink_sha256']
    assert sorted(k for k,v in result.items() if 'release_board' in v)==['chrram','m5']
    print('1302/1303 board image count',len(result))
    (ROOT/'audit.json').write_text(json.dumps(result,indent=2))
    return result
if __name__=='__main__':audit()
