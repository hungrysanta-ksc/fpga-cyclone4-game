"""Read-only .nes inventory using the linked ARM selector, plus optional offline hints."""
import argparse
import csv
import hashlib
import html
import json
from collections import Counter
from pathlib import Path
import re
import sys
import zlib

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT.parent / '.tools/arm259-python'))
from check_ff3_sd1043 import Machine, fat16


class Selector:
    def __init__(self, edition):
        src = ROOT.parent / f'probes/nes-cart{edition}/release/link/src'
        self.cpu = Machine(src, fat16())
        self.legacy_surom = {0xa1489f3e}
        if "0xc913299cu" in (src/"nes_mmc479.h").read_text():
            self.legacy_surom.add(0xc913299c)
        policy=(src/'nes_mmc479.h').read_text()
        if '0x69ecbeaau' in policy:self.legacy_surom.add(0x69ecbeaa)
        self.ram_profile='nes_m5_ram_profile' in policy
        self.common_uxrom = "nes_ux_config" in self.cpu.sym
        self.common_cnrom = "nes_cn_direct" in self.cpu.sym
        self.firmware = hashlib.sha256((src/'obj-nes-100/firmware.stm').read_bytes()).hexdigest()
        line = next(line for line in (src/'nes_menu_diagnostic.c').read_text().splitlines()
                    if 'const char boards[]' in line)
        self.names = re.findall(r'"([\w-]+)\\0"', line)
        code = (src/'nes_cartridge_header.h').read_text()
        self.mappers = set(map(int, re.findall(r'c->mapper==(\d+)\b', code)))
        if '!c->mapper ' in code:
            self.mappers.add(0)
        self.cache = {}

    def __call__(self, h, size):
        key = h, size
        if key not in self.cache:
            ptr = 0x0807fc00
            self.cpu.u.mem_write(ptr, h.ljust(16, b'\0'))
            self.cache[key] = self.cpu.call('nes_image_id', ptr, size)
        return self.cache[key]


def size_bytes(low, high, shift):
    if high != 15:
        return (low + (high << 8)) << shift
    return (1 << (low >> 2)) * (2 * (low & 3) + 1)


def examine(file, selector, db):
    # No path, game title or reference-database lookup participates in selection.
    with file.open('rb') as f:
        h = f.read(16)
        size = file.stat().st_size
        row = dict(size=size, header=h.hex(), status='형식 확인', board='')
        if size > 0xffffffff or len(h) < 16 or h[:4] != b'NES\x1a':
            return dict(row, reason='파일 크기 또는 iNES 식별자 확인')
        ext = h[7] & 12 == 8
        dirty = h[7:] == b'DiskDude!'
        mapper = (h[6] >> 4) | (0 if dirty else h[7] & 240) | ((h[8]&15)<<8 if ext else 0)
        prg = size_bytes(h[4], h[9]&15 if ext else 0, 14)
        chr_rom = size_bytes(h[5], h[9]>>4 if ext else 0, 13)
        skip = 512 if h[6]&4 else 0
        tail = size - 16 - skip - prg - chr_rom
        row.update(format='NES 2.0' if ext else 'iNES', mapper=mapper, sub=h[8]>>4 if ext else 0,
                   prg=prg, chr=chr_rom, mirroring='4' if h[6]&8 else 'V' if h[6]&1 else 'H',
                   battery=bool(h[6]&2), trainer=bool(skip), tail=tail,
                   ram=0 if dirty else h[10] if ext else h[8], chr_ram=h[11] if ext else 0)
        b = selector(h, size)
        row['header_id'] = b
        sha = hashlib.sha256(h)
        crc = zlib.crc32(h)
        payload = 0
        padding = None
        uniform = True
        trainer = f.read(skip)
        sha.update(trainer)
        crc = zlib.crc32(trainer, crc)
        offset = 0
        while data := f.read(131072):
            sha.update(data)
            crc = zlib.crc32(data, crc)
            payload = zlib.crc32(data, payload)
            if b == 0x8e and offset + len(data) > 0xba000:
                extra = data[max(0,0xba000-offset):]
                if padding is None:
                    padding = extra[0]
                uniform &= extra.count(padding) == len(extra)
            offset += len(data)
        if offset + 16 + len(trainer) != size:
            return dict(row, reason='검사 도중 파일 크기 변경')
    row.update(crc32=f'{crc:08x}', payload_crc32=f'{payload:08x}', sha256=sha.hexdigest())
    hint = db.get(row['payload_crc32'])
    if hint:
        row['db'] = dict(mapper=hint[5], prg_kib=hint[6], chr_kib=hint[7], mirroring=hint[12])
        row['differences'] = [k for k,v in [('mapper',str(mapper)),('prg_kib',str(prg//1024)),
            ('chr_kib',str(chr_rom//1024)),('mirroring',row['mirroring'].lower())]
            if row['db'][k] and row['db'][k].lower()!=v]
    if not b:
        if tail or not prg:
            return dict(row, reason=f'헤더와 크기 차이 {tail:+} B' if tail else 'PRG 없음')
        if not dirty and ((not ext and h[7]&12) or h[7]&3 or (h[12]&3 if ext else h[9]&1)):
            return dict(row, reason='헤더 예약 비트·콘솔·지역 설정 확인')
        if mapper not in selector.mappers:
            return dict(row, status='매퍼 미지원', reason=f'매퍼 {mapper} 회로 필요')
        reason = '서브매퍼·ROM/RAM 크기·배선 또는 헤더 확인'
        if mapper == 0:
            reason = '표준 NROM은 16/32 KiB PRG + 8 KiB CHR ROM, 외부 RAM·트레이너 없음'
        if mapper == 2 and selector.common_uxrom:
            reason = 'UxROM은 PRG 32/64/128/256 KiB, CHR RAM 8 KiB, 서브매퍼 0–2 또는 별도 배터리 배선 확인'
            if len(selector.names)>=50:
                reason += ' / NES 2.0 2.2 V, PRG 256/512 KiB, WRAM + CHR RAM 8 KiB'
        if mapper == 3 and selector.common_cnrom:
            reason = 'CNROM은 PRG 16/32 KiB, CHR 8/16/32 KiB, 서브매퍼 0–2 또는 별도 128 KiB 확장 배선 확인'
        if skip:
            reason = '트레이너와 RAM 배선 조합 확인'
        return dict(row, status='구성 미지원', reason=reason)
    # These are the post-header checks in retail_stage1054, verified by the loader audit.
    if b==0x86 and crc in selector.legacy_surom and not h[8]:
        b=0x8f
    limited = {0x84:{0x9ac62bb9,0xf0bb7202},0x8c:{0x806521a1}}
    if selector.ram_profile and h[7:12]==bytes([8,0,0,0x70,7]):
        del limited[0x84]
    if b==0x86 and not ext and h[8]!=4:
        limited[b]={0x6f8906ad}
    if b==0x81 and h[6]==0x30 and not selector.common_cnrom:
        limited[b]={0x6118313f}
    if b==0x81 and mapper==0:
        limited[b]={0xd6aa21b6}
    if (b in limited and crc not in limited[b]) or not uniform:
        return dict(row,status='내용 확인',reason='CRC 제한' if uniform else 'CHR 패딩 불일치')
    board=selector.names[b-0x7c]
    if not ext and len(selector.names)>=49:
        if b==0xaa and crc==0x58b95757:
            return dict(row,board='fcgx',status='로더 대상',effective_id=0xab,effective_mapper=16,
                        effective_battery=False,reason='구형 매퍼 16 저주소 FCG 보정')
        if b==0xac and crc!=0x5de78f74:
            return dict(row,status='내용 확인',reason='구형 매퍼 16의 쓰기 주소 확인 필요')
    if b==0xaa and not ext:
        if crc not in (0x2688c123,0xae9a9c3d):
            return dict(row,status='내용 확인',reason='구형 매퍼 16의 저장 칩과 쓰기 주소 확인 필요')
        if crc==0x2688c123:b=0xa9
        return dict(row,board='b159x' if b==0xa9 else 'b16e',status='로더 대상',effective_id=b,
                    effective_mapper=159 if b==0xa9 else 16,effective_battery=True,
                    reason='구형 매퍼 16 직렬 저장 보정')
    if b==0xa9 and chr_rom==262144:board='b159x'
    if b==0xa8:
        if chr_rom==262144:board='t48x'
        fix=crc in (0xe97c51a4,0xb04ece9e)
        return dict(row,board=board,status='로더 대상',effective_id=b,effective_mapper=48 if fix else mapper,
                    effective_mirroring='H' if fix else row['mirroring'],
                    reason='매퍼 48·수평 미러링 보정' if fix else f'매퍼 {mapper} 헤더 판별')
    if b==0x8e and prg+chr_rom==0xc0000:
        board='m165x'
    if b==0x97 and h[6]&1:
        board='m4sv'
    if b==0x98 and h[6]&1:
        board='m4lv'
    if b==0x89 and prg==65536:
        board='m4tv'
    correction=(b==0xa7 and crc==0xbdf55be5) or (b==0x81 and crc==0x6118313f and selector.common_cnrom)
    if b==0x81 and mapper==0:
        correction=True
        row['effective_mapper']=3
    if b in (0x82,0xb0):
        row['prg_banks']=prg//32768
        row['bus_conflict']='AND' if row['sub']==2 else 'direct'
        row['effective_mirroring']='1-screen A/B'
    if b in (0xa4,0x9d,0xad) and selector.common_uxrom:
        row['prg_banks']=prg//16384
        row['bus_conflict']={0:'없음 기본값' if prg==262144 else 'AND 기본값',1:'없음',2:'AND'}[row['sub']]
        row['effective_mirroring']=row['mirroring']
    if b==0x81 and selector.common_cnrom:
        row['chr_banks']=chr_rom//8192
        row['bus_conflict']={0:'AND 기본값',1:'없음',2:'AND'}[row['sub']]
        row['effective_mirroring']='V' if correction else row['mirroring']
    return dict(row,board=board,status='로더 대상',effective_id=b,
                reason='매퍼 3·수직 미러링 보정' if b==0x81 and mapper==0 else '수직 미러링 보정' if correction else 'CRC 판별' if b in limited or b!=row['header_id'] else '헤더 판별')


def scan(paths, selector, db):
    seen, groups, rows = {}, set(), []
    files=set()
    for path in paths:
        if not path.exists():
            raise FileNotFoundError(path)
        for f in ([path] if path.is_file() else path.rglob('*')):
            if f.suffix.lower()=='.nes' and f.is_file():
                files.add(f.resolve())
    for file in sorted(files):
        try:
            r=examine(file,selector,db)
        except OSError as e:
            r=dict(status='읽기 실패',board='',reason=str(e))
        r['path']=str(file)
        if 'sha256' in r:
            key=r['sha256']
            if key in seen:
                r['duplicate_of']=seen[key]
            else:
                seen[key]=str(file)
            group=tuple(r.get(k) for k in ('status','board','format','mapper','sub','prg','chr','ram','chr_ram','mirroring','trainer','battery','reason'))
            r['representative']=group not in groups
            groups.add(group)
        rows.append(r)
    return rows


def report(rows, edition, firmware):
    counts=Counter(r['status'] for r in rows)
    duplicates=sum('duplicate_of' in r for r in rows)
    return dict(edition=edition, firmware_sha256=firmware, files=len(rows), duplicates=duplicates,
                counts=counts, rows=rows)


def page(data):
    esc=lambda s:html.escape(str(s))
    summary=' · '.join(f'{esc(k)} {v}' for k,v in data['counts'].items())
    result=[f"""<!doctype html><html lang="ko"><meta charset="utf-8"><title>NES 호환성 진단</title>
<style>body{{font:15px/1.6 system-ui;margin:3%}}td,th{{padding:7px;text-align:left;border-bottom:1px solid #ddd}}th{{position:sticky;top:0;background:#eef3f7}}input,select{{padding:8px;margin:8px}}table{{width:100%;font-size:14px}}.review{{background:#fff2dc}}small{{color:#456}}</style>
<h1>NES {data['edition']} 호환성 진단</h1><p>총 {data['files']}개 · 중복 {data['duplicates']}개 · {summary}</p>
<p>로더 대상은 펌웨어의 헤더 선택과 알려진 내용 검사를 통과한 파일입니다. 실제 플레이와 저장은 별도 검증이 필요합니다. DB 제안값은 참고 정보입니다. — 표시는 대조 기록이 없다는 뜻입니다.</p>
<input id="q" placeholder="파일명, 매퍼, 보드 검색"><select id="mode"><option>전체</option><option>미지원·확인 필요</option><option>구성별 첫 파일</option><option>DB 차이</option><option>중복</option></select><span id="n"></span>
<table><thead><tr>"""+''.join(f'<th>{x}</th>' for x in ('폴더 / 파일','판정','매퍼.서브','PRG / CHR KiB','헤더','보드','사유','DB 제안값','CRC32'))+'</tr></thead><tbody>']
    for r in data['rows']:
        path=Path(r['path'])
        labels={'mapper':'매퍼','prg_kib':'PRG','chr_kib':'CHR','mirroring':'미러링'}
        diff=', '.join(f"{labels[k]} {r['db'][k]}" for k in r.get('differences',[]))
        flags=''.join(str(i+1) for i,v in enumerate((not r['board'],r.get('representative'),diff,'duplicate_of' in r)) if v)
        cells=[path.parent.name+' / '+path.name,r['status'],f"{r['mapper']}.{r['sub']}" if 'mapper' in r else '',
            f"{r['prg']/1024:g} / {r['chr']/1024:g}" if 'prg' in r else '',r.get('format','')+' '+r.get('mirroring',''),
            r['board'],r['reason']+(f" · CHR {r['chr_banks']}뱅크 · 충돌 {r['bus_conflict']}" if 'chr_banks' in r else f" · PRG {r['prg_banks']}뱅크 · 충돌 {r['bus_conflict']}" if 'prg_banks' in r else ''),diff or ('비교 항목 일치' if 'db' in r else '—'),r.get('crc32','')]
        result.append(f'<tr title="{esc(path)}" data-f="{flags}" class="{"review" if not r["board"] else ""}">'+
                      ''.join(f'<td>{esc(v)}</td>' for v in cells)+'</tr>')
    result.append("""</tbody></table><script>
const q=document.querySelector('#q'),m=document.querySelector('#mode'),rows=[...document.querySelectorAll('tbody tr')];
function update(){let n=0;for(const r of rows){r.hidden=!!((m.selectedIndex&&!r.dataset.f.includes(m.selectedIndex))||!r.textContent.toLowerCase().includes(q.value.toLowerCase()));if(!r.hidden)n++}document.querySelector('#n').textContent=n+'개'}
q.oninput=m.onchange=update;update()</script></html>""")
    return ''.join(result)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('paths',type=Path,nargs='*')
    p.add_argument('--edition',type=int,default=1152)
    p.add_argument('--db',type=Path,help='Optional MesenNesDB.txt for annotations')
    p.add_argument('--out',type=Path,help='Report directory')
    args=p.parse_args()
    db={}
    if args.db:
        with args.db.open(encoding='utf-8-sig') as f:
            db={v[0].lower():v for v in csv.reader(f) if len(v)>=13}
    selector=Selector(args.edition)
    folders=['test','nes2','nes3','nes4']
    if args.edition>=1134:folders.append('nes5')
    if args.edition>=1136:folders.extend(['nes6','fixed1'])
    paths=args.paths or [Path.home()/'Downloads'/n for n in folders]
    data=report(scan(paths,selector,db),args.edition,selector.firmware)
    out=args.out or ROOT.parent/f'probes/nes-cart{args.edition}/inventory'
    out.mkdir(parents=True,exist_ok=True)
    (out/'compat.json').write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding='utf-8')
    (out/'compat.html').write_text(page(data),encoding='utf-8')
    print(data['files'],data['counts'],out)

if __name__=='__main__':
    main()
