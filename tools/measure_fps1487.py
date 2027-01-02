# SPDX-License-Identifier: MIT
"""Final RUN display ACKs. 1487 replaces the map samples with spatial OBJ counts."""
from itertools import accumulate
from pathlib import Path
from struct import unpack_from
from statistics import correlation,mean
from hashlib import sha256
from zipfile import ZipFile,ZIP_DEFLATED
from zlib import crc32
import re,json,sys
from arm_fps1487 import PRIOR,OUT,TARGETS
from check_fps1487 import stats
from check_cart1426 import FIRMWARE

def read(ver,index):
    tag=f'{ver}'+(f' ({index})' if index else '')
    def load(kind,ext='txt'):
        return (Path.home()/'Downloads'/f'nes-{kind}-debug{tag}.{ext}').read_bytes()
    dat=load('frame','bin')
    last=dict(x.split('=',1) for x in load('game-last').decode().split())
    stop=load('stop','bin')
    stages=[m.groups() for line in load('progress').decode().splitlines()
            if (m:=re.match(rf'DEBUG{ver} seq=\d+ stage=(\w+) (\d+)/(\d+) elapsed_ms=(\d+)',line))]
    end=max(i for i,row in enumerate(stages) if row[0]=='DISPLAY_STOPPED')
    assert [r[0] for r in stages[end-1:end+3]]==['DISPLAY_NEXT','DISPLAY_STOPPED','STOP_START','STOP_DONE']
    assert stages[-1][:3]==('MENU_PREPARED','65536','65536') and len(stop)==328
    assert tuple(map(int,stages[end][1:3]))==unpack_from('<III',stop)[::2]
    assert last['start']==last['stop']==last['rt']=='1' and last['err']==last['plan']=='0'
    # guard() latches DEADLINE first. Its enclosing planner callback can
    # still return false before fail() snapshots the video status again.
    if last['video']!='0':
        assert ver>=1487 and last['video']=='7' and last['sink']=='0' and last['rx']=='0'
    assert last['menu']=='PREPARED_RESET_HELD' and int(last['crc'],16)==TARGETS[int(last['id'],16)]
    if ver<1487:assert last['id']=='a2'
    magic,version,n,ack,dwt,fail,partial,gen=unpack_from('<8I',dat)
    assert len(dat)==7616 and magic==0x3531425a and version==ver and dwt and not fail
    assert 1<n<=2016 and n==int(last['frames']) and gen==int(last['gen'])
    gaps=[v*2048/84000 for v in unpack_from(f'<{n}H',dat,3008)]
    elapsed=list(accumulate(gaps))
    assert 59500<ack*10<=60000 and abs(elapsed[-1]-ack*10)<15
    bins=[unpack_from('<23I',dat,464+92*i) for i in range(12)]
    assert sum(r[0] for r in bins)==n and all(r[12]==16*(r[11]+r[14]) for r in bins)
    def window(lo,hi):
        gs=[g for g,t in zip(gaps,elapsed) if lo*1000<=t<hi*1000]
        # ACK timestamps and 5s frame-start counters can differ by one frame.
        r=list(map(sum,zip(*bins[lo//5:hi//5])))
        return dict(ack_count=len(gs),fps=round(len(gs)/(hi-lo),4),over60=sum(g>60 for g in gs),
            p95=round(sorted(gs)[(95*len(gs)-1)//100],2),max_ms=round(max(gs),2),started=r[0],
            **{k:round(scale*r[j]/r[0],3) for k,j,scale in [('obj_tiles',14,1),('used_obj',17,1),
               ('bytes',12,1),('dirty_rows',18,1),('input_ms',1,10),('plan_ms',2,10),('seal_phase_ms',3,10)]})
    result=dict(crc=last['crc'],frames=n,generation=gen,last_ack_ms=ack*10,io=last['io'],partial=partial,
        stop_menu=True,failed=fail,negative=unpack_from('<I',dat,7444)[0],whole=window(0,60),
        final10=window(50,60),windows=[window(i,i+5) for i in range(0,60,5)])
    if ver>=1487:
        result['exit_video']=int(last['video'])
        if result['exit_video']:
            sent,received=map(int,last['io'].split('/'))
            assert partial==1 and ack*10>=59950 and sent==received+1 and last['win']=='2'
        hist,marks=stats(dat,n)
        groups={}
        for i,(count,objs,writes,rx,plan,seal) in enumerate(hist):
            if not count:continue
            gs=[v for v,j in zip(gaps,marks) if j==i]
            groups[str(2*i)]=dict(frames=count,over60=sum(v>60 for v in gs),
                avg_gap_ms=round(mean(gs),3),pieces=round(objs/count,2),obj_tiles=round(writes/count,2),
                phases_ms=[round(v*256/84000/count,3) for v in (rx,plan,seal)])
        result['density']=groups
    return result

def build():
    h=OUT/'handoff'
    h.mkdir(exist_ok=True)
    root=OUT/'fixed'
    data={}
    with ZipFile(PRIOR/'handoff/NES-1486-DEBUG-SD-ROOT.zip') as z:
        manifest=json.loads(z.read('manifest.json'))['files']
        for k in ['m3nu.bin','fpga_base.bi3','nes-m36.bi3','nes-mn4.bi3','nes-v47.bi3']:
            blob=z.read('sd2snes/'+k)
            assert sha256(blob).hexdigest()==manifest[k]
            data[k]=blob
    fw=data['firmware.stm']=(root/'debug'/FIRMWARE).read_bytes()
    size,crc,inv=unpack_from('<III',fw,8)
    assert fw[:4]==b'STM3' and len(fw)==size+512<=212992 and crc32(fw[512:])==crc==(inv^0xffffffff)
    assert all(x in fw for x in (b'debug1487',b'DEBUG1487'))
    cases=json.loads((OUT/'checked.json').read_bytes())
    assert sum(r['frames'] for r in cases.values())==101
    name='NES-1487-TMNT-DEBUG-SD-ROOT.zip'
    guide="""1487 닌자거북이 전용 디버그
1486이 설치된 SD 카드 루트에 sd2snes 폴더를 덮어쓰세요. 기존 파일은 지우지 마세요.
NES는 한글판 1f590c8c, 미국판 dbb3bc30, 터틀 파워 a86bdda9 세 파일만 지원합니다.
한글판 슬롯 3을 불러온 뒤 60초간 이동과 공격을 진행합니다.
첫 회는 거리를 벌리고, 둘째 회는 적과 가까이 붙고, 셋째 회는 평소대로 플레이하세요.
회차마다 자동 종료 후 debug1487 로그 네 개를 보관하세요.
일반 사용으로 돌아갈 때 1486 배포판 전체를 덮어쓰세요."""
    with ZipFile(h/name,'w',ZIP_DEFLATED,compresslevel=9) as z:
        for k,v in data.items():z.writestr('sd2snes/'+k,v)
        z.writestr('README-KO.txt',guide.encode('utf-8-sig'))
        z.writestr('manifest.json',json.dumps(dict(edition=1487,profile='debug-tmnt',
            files={k:sha256(v).hexdigest() for k,v in data.items()}),indent=2))
    with ZipFile(h/name) as z:
        assert z.testzip() is None and all(z.read('sd2snes/'+k)==v for k,v in data.items())
    digest=sha256((h/name).read_bytes()).hexdigest()
    (h/'SHA256.txt').write_text(digest+'  '+name+'\n')
    result=dict(debug_1487=dict(name=name,sha256=digest,bytes=len(fw),headroom=212992-len(fw),tests=cases))
    for ver in (1485,1486):
        runs=[read(ver,i) for i in range(3)]
        samples=[row for r in runs for row in r['windows']]
        result[str(ver)]=dict(runs=runs,means={k:round(mean(r['whole'][k] for r in runs),4) for k in runs[0]['whole']},
             correlations={k:round(correlation([s[k] for s in samples],[s['fps'] for s in samples]),4)
                           for k in ('obj_tiles','used_obj','bytes','plan_ms','seal_phase_ms')})
        print(ver,result[str(ver)]['means'],result[str(ver)]['correlations'])
    print(name,len(fw),digest)
    (Path(__file__).resolve().parents[1]/'analysis/nes-fps1487.json').write_text(json.dumps(result,indent=2)+'\n',newline='\n')

if __name__=='__main__':
    if len(sys.argv)>1:
        for index in sys.argv[1:]:print(json.dumps(read(1487,int(index))))
    else:build()
