# SPDX-License-Identifier: MIT
"""Compare cartridge metadata only. No game data is exported."""
import xml.etree.ElementTree as ET
from collections import defaultdict,Counter
from pathlib import Path
from hashlib import sha256
import ctypes,re,sys,json,subprocess
from arm_fps1492 import OUT
from nes_library1458 import paths
ROOT=OUT.parent/'audit'
SRC=OUT/'fixed/release/link/src'
def profiles():
    menu=(SRC/'nes_menu_diagnostic.c').read_text()
    main=menu[menu.index('static unsigned read_cart_profile'):menu.index('/* Directory scanning')]
    (ROOT/'profile.c').write_text('#include "nes_cartridge_header.h"\n#include <stdio.h>\n'+main+r"""
int main(void){
  uint32_t size; unsigned char h[16];
  while(scanf("%u",&size)==1){
    for(int i=0;i<16;i++) {unsigned u;if(scanf("%2x",&u)!=1)return 2;h[i]=(unsigned char)u;}
    printf("%u\n",nes_image_id(h,size));
  }
  return 0;
}
""")
    from shutil import copyfile
    copyfile(SRC/'nes_cartridge_header.h',ROOT/'nes_cartridge_header.h')
    subprocess.run(['cl','/nologo','/std:c11','/utf-8','profile.c'],check=True,cwd=ROOT)
    data=[]
    for f in paths('.nes'):
        with f.open('rb') as fp:h=fp.read(16)
        if len(h)!=16 or h[:4]!=b'NES\x1a':continue
        m=(h[6]>>4)|(h[7]&240)|((h[8]&15)<<8 if h[7]&12==8 else 0)
        data.append((f.name,m,f.stat().st_size,h.hex()))
    rows=''.join(f'{n} {h}\n' for _,_,n,h in data)
    ids=subprocess.check_output([ROOT/'profile.exe'],input=rows.encode(),cwd=ROOT).splitlines()
    assert len(ids)==len(data)
    inventory=[(m,int(k),name) for (name,m,_,_),k in zip(data,ids)]
    (ROOT/'local.json').write_text(json.dumps(inventory,ensure_ascii=False,indent=2),encoding='utf8')
    # Probe legacy cartridge sizes even when no original ROM is available.
    shapes=[(1,32,32),(1,64,128),(1,256,128),(4,128,64),(4,256,0),
            (4,512,128),(7,128,0),(7,64,0),(5,512,128),(1,128,128),(7,256,0)]
    selected={}
    for m,prg,chr_size in shapes:
        samples=[]
        for wiring in range(4):
            for ram in (0,1):
                h=b'NES\x1a'+bytes([prg//16,chr_size//8,((m&15)<<4)|wiring,m&240,ram])+bytes(7)
                samples.append(f'{16+(prg+chr_size)*1024} {h.hex()}\n')
        result=subprocess.check_output([ROOT/'profile.exe'],input=''.join(samples).encode(),cwd=ROOT)
        selected[f'{m}/{prg}/{chr_size}']=sorted(set(map(int,result.split()))-{0})
    print('shapes',selected)
    assert selected['7/256/0'] and selected['1/128/128']
    summary=json.loads((ROOT/'summary.json').read_bytes())
    summary.update(legacy_profiles=selected,local_headers=len(ids),local_routed=sum(bool(int(i)) for i in ids))
    (Path(__file__).resolve().parents[1]/'analysis/nes-cart1492.json').write_text(json.dumps(summary,indent=2)+'\n',newline='\n')
    print('local',len(data),sum(bool(int(i)) for i in ids))
    for x in inventory:
        if not x[1]:print(x)
def compare():
    header=(SRC/'nes_cartridge_header.h').read_text()
    supported={0,*map(int,re.findall(r'c->mapper==(\d+)',header)),*map(int,re.findall(r'\{(\d+),',header.split('layouts[]={')[1].split('};')[0]))}
    mesen=set(map(int,re.findall(r'(?m)^\t\tcase (\d+):(?!\s*break;)',(ROOT/'MapperFactory.cpp').read_text(encoding='utf8'))))
    print('profile',len(supported),sorted(supported))
    z=ctypes.CDLL('C:/Program Files/Git/mingw64/bin/zlib1.dll')
    combine=z.crc32_combine
    combine.argtypes=[ctypes.c_uint,ctypes.c_uint,ctypes.c_long]
    combine.restype=ctypes.c_uint
    nest={}
    for c in ET.parse(ROOT/'NstDatabase.xml').iter('cartridge'):
        if c.get('system') in ('Famicom','NES-NTSC') and c.find('board').get('mapper'):
            nest[int(c.get('crc'),16)]=int(c.find('board').get('mapper'))
    groups=defaultdict(list)
    records=[]
    for x in ET.parse(ROOT/'nes.xml').findall('software'):
        title=x.findtext('description')
        if not re.search(r'\((Japan|USA|World)(?:\)|,)',title) or re.search('unlicensed|pirate|bootleg|prototype|hack|homebrew',title,re.I):continue
        slot=x.find("./part/feature[@name='slot']")
        if slot is None:continue
        k=slot.get('value')
        h=0
        try:
            for area in ('prg','chr'):
                for m in x.findall("./part/dataarea[@name='"+area+"']/rom"):
                    h=combine(h,int(m.attrib['crc'],16),int(m.attrib['size'],0))
        except (KeyError,ValueError):continue
        if h not in nest:continue
        mapper=nest[h]
        if mapper not in supported and mapper in mesen:
            groups[mapper].append((k,title))
            records.append((mapper,k,title,x.findtext('publisher'),x.get('name')))
    for k,g in sorted(groups.items()):print(k,len(g),sorted(set(x for x,y in g)),[y for x,y in g][:3])
    (ROOT/'matches.json').write_text(json.dumps(sorted(records),ensure_ascii=False,indent=2),encoding='utf8')
    summary=dict(inputs={x:sha256((ROOT/x).read_bytes()).hexdigest() for x in ['MapperFactory.cpp','nes.xml','NstDatabase.xml']},profile=sorted(supported),mesen_cases=sorted(mesen),cross_check={k:len(g) for k,g in sorted(groups.items())})
    (ROOT/'summary.json').write_text(json.dumps(summary,indent=2))
if __name__=='__main__':
    compare()
    profiles()
