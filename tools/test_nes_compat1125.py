"""Parity with both final ARM links, unknown images and optional metadata."""
from nes_compat import Selector, examine, scan, page, report, ROOT
from check_ff3_sd1043 import Machine, fat16
import json
from pathlib import Path
from tempfile import TemporaryDirectory


def check(edition=1125):
    OUT = ROOT.parent/f'probes/nes-cart{edition}'
    sel=Selector(edition)
    debug=Machine(OUT/'debug/link/src',fat16())
    for mapper in range(4096):
        h=b'NES\x1a'+bytes([2,1,(mapper&15)<<4,(mapper&240)|8,mapper>>8])+bytes(7)
        debug.u.mem_write(0x0807fc00,h)
        b=sel(h,40976)
        assert b==debug.call('nes_image_id',0x0807fc00,40976)
        assert (b==0xa7)==(mapper==0)
    with TemporaryDirectory() as tmp:
        root=Path(tmp)
        file=root/'new & unknown.NES'
        for fmt in (0,8):
            for prg in (1,2):
                for vertical in (0,1):
                    h=b'NES\x1a'+bytes((prg,1,vertical,fmt))+bytes(8)
                    file.write_bytes(h+bytes(16384*prg+8192))
                    r=examine(file,sel,{})
                    assert r['board']=='nr0'
                    hint=['']*16
                    hint[5]='99'
                    hinted=examine(file,sel,{r['payload_crc32']:hint})
                    assert hinted['board']=='nr0' and hinted['differences']==['mapper']
        (root/'duplicate.nes').write_bytes(file.read_bytes())
        (root/'short.nes').write_bytes(h)
        (root/'empty.nes').write_bytes(b'')
        (root/'other.sav').write_bytes(b'')
        data=report(scan([root,file],sel,{}),edition,sel.firmware)
        assert data['files']==4 and data['duplicates']==1 and data['counts']['로더 대상']==2
        assert 'new &amp; unknown' in page(data)
    # Real folder walk with unique, anonymous payloads and mixed wiring.
    with TemporaryDirectory() as tmp:
        root=Path(tmp)
        for i in range(4096):
            folder=root/str(i%16)
            folder.mkdir(exist_ok=True)
            h=b'NES\x1a'+bytes([1,1,i&1,8 if i&2 else 0])+bytes(8)
            (folder/f'{i}.nes').write_bytes(h+i.to_bytes(2,'little')+bytes(24574))
        bulk=report(scan([root],sel,{}),edition,sel.firmware)
        assert bulk['files']==4096 and not bulk['duplicates']
        assert all(r['board']=='nr0' for r in bulk['rows'])
        assert sum(r['representative'] for r in bulk['rows'])==4
        assert page(bulk).count('<tr title=')==4096
    # Compare the same local corpus by content, never publish filenames.
    inventory=json.loads((OUT/'inventory/compat.json').read_bytes())
    assert inventory['firmware_sha256']==sel.firmware
    names=['audit','audit-nes2','audit-nes3','audit-nes4']
    if edition>=1134:names.append('audit-nes5')
    if edition>=1136:names.extend(['audit-nes6','audit-fixed1'])
    audit=[r for name in names
           for r in json.loads((OUT/(name+'.json')).read_bytes())]
    def signature(r):
        return r['crc32'],r['header_id'],r.get('board','')
    assert sorted(map(signature,inventory['rows']))==sorted(map(signature,audit))
    assert all(bool(r.get('board'))==(r['result']=='loader_pass') for r in audit)
    print('PASS 4096 files, 4096 mapper numbers, 8 NROM cases, DB on/off, duplicates, malformed files, linked audit',len(audit))

if __name__=='__main__':check()
