"""Send capture query values through the linked receiver and planner.
Repacketize as literal records. D0/D3 and tile production use the existing
M4 test callbacks, so the results do not measure bus timing or display FPS.
"""
import json,struct
from prepare_cart1106 import OUT, PRIOR, CARTS, GAMES
from build_nes_game164 import palette
from check_nes_game478 import Machine,ELFFile


def fields(key,*,OUT=OUT,edition=1106):
    parts=[[] for k in range(8)]
    log=OUT/f'replay-{edition}-{key}-vsim.log'
    for line in log.read_text(errors='replace').splitlines():
        if line.startswith('# WORD '):
            _,_,kind,index,value=line.split()
            group=parts[int(kind)]
            assert int(index)==len(group)
            group.append(int(value,16))
    return parts


def blocks(parts,wide=False,generation=1):
    packets=[bytearray()]
    def emit(kind,index,value):
        item=struct.pack('>HH',kind<<13|index,generation)+value.to_bytes([2,1,7,5,7,1,2,8][kind],'big')
        if len(packets[-1])+len(item)>256:packets.append(bytearray())
        packets[-1].extend(item)
    maps,rows,objects,exceptions,raster,colors,_,pixels=map(len,parts)
    assert rows==raster==224 and maps and maps%33==0 and colors in (32,64) and pixels%256==0
    emit(7,0,((0x2236 if wide else 0x2234)<<48)|(maps//33<<42)|(colors//32<<36)|(224<<28)|
         (objects<<20)|(exceptions<<12)|(pixels//256))
    for k,group in enumerate(parts[:6]):
        if k==0 and wide:
            for i in range(0,maps,3):
                a,b,c=group[i:i+3]
                assert (a|b|c)<1<<18
                emit(7,0x1e00|(i>>8),((i&255)<<54)|(a<<36)|(b<<18)|c)
        elif k in (1,5):
            for i in range(0,len(group),8):
                emit(7,0x1800|(k<<8)|7,int.from_bytes(bytes(group[i:i+8]),'big'))
        else:
            for i,v in enumerate(group):emit(k,i,v)
    total=sum(map(len,parts[:6]))
    emit(7,4,total<<16)
    for i in range(0,pixels,10):
        chunk=parts[7][i:i+10]
        v=0
        for x in chunk:v=(v<<6)|x
        emit(7,0x1000+i,(len(chunk)<<60)|v)
    emit(7,1,((total+pixels)<<16)|pixels)
    packets.append(bytearray())
    emit(7,3,0)
    return [bytes(b) for b in packets]


def execute(root,mode,key,parts,*,CARTS=CARTS,GAMES=GAMES,inspect_frame=None):
    src=root/mode/'link/src'
    m=Machine(src,palette(),buffers=(0x20008000,0x2000c000,0x20011000,0x20014000))
    with (src/'obj-nes-100/sd2snes.elf').open('rb') as f:
        addr=ELFFile(f).get_section_by_name('.symtab').get_symbol_by_name('nes_board_id')[0]['st_value']
    m.u.mem_write(addr,bytes([CARTS[GAMES[key.split('-')[0]][0]][0]]))
    m.packets=blocks(parts,wide=GAMES[key.split('-')[0]][0] in ('ex5w','ex5s','m12','m5z','m5a'))
    m.index=m.start_token=m.spi_calls=0
    m.prepared=False
    buf=0x20015000
    for i,b in enumerate(m.packets):
        m.index=i
        if m.state_value()==2:
            assert m.call('nes_native165_prepare',[m.state,1,m.spi|1,0])==1
        m.u.mem_write(buf,b)
        assert m.call('nes_native165_packet',[m.state,i,buf,len(b)])==1,(key,i,m.state_value(),
            m.u.mem_read(m.state+m.layout['nes_native165']['error'],1))
    assert m.state_value()==4
    assert m.call('nes_resident211_begin',[m.resident,1,1,1,m.writer|1,0])==1
    video=m.layout['nes_native_video165']
    if inspect_frame:
        finish=inspect_frame(key,m,m.writer,m.video,video)
    valid=m.call('nes_native_video211_plan',[m.state,m.lut,m.video,m.resident])
    def field(k):return m.u.mem_read(m.video+m.layout['nes_native_video165'][k],1)[0]
    report=dict(valid=valid,error=field('error'),mask=field('display_mask'),groups=field('groups'),plans=len(m.plans))
    if valid and inspect_frame:
        # A scroll effect can create over 50 five-byte runs.
        size=int.from_bytes(m.u.mem_read(m.video+video['hdma_size'],2),'little')
        assert 0<size<=1121
        table=m.u.mem_read(m.video+video['hdma'],size)
        assert table[-1]==0 and len(table)%5==1
        scroll=[]
        for n,x,y in struct.iter_unpack('<BHH',table[:-1]):
            assert 1<=n<=127
            scroll.extend([(x,y)]*n)
        assert len(scroll)==224
        report.update(finish(scroll,[parts[k] for k in (0,1,4,2,3,5,7)]))
    return report


def verify():
    report={}
    for name in json.loads((OUT/'raster.json').read_bytes()):
        parts=fields(name)
        links={mode:execute(OUT,mode,name,parts) for mode in ('debug','release')}
        print(name,links,flush=True)
        assert links['debug']==links['release'] and links['debug']['valid']==1 and links['debug']['plans']
        if name=='joe-start':
            links['old_arm_new_rows']=execute(PRIOR,'debug',name,parts)
            assert links['old_arm_new_rows']['error']==3
        if name=='chip2-title':assert links['debug']['mask']==0x1a
        report[name]=links
    (OUT/'planner.json').write_text(json.dumps(report,indent=2))
    return report


if __name__=='__main__':verify()
