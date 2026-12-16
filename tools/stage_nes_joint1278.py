# SPDX-License-Identifier: MIT
"""Pair the M4B client with an ACK-based 24-row strip sender. Other boards retain op10/23."""
import json,sys,shutil
from stage_nes_joint1277 import ROOT as PREV, make, once
from stage_nes_hybrid1275 import BOARD
from build_ff3_menu_client import LOADER_SOURCE,build

ROOT=PREV.with_name('nes-window1278')
CLIENT=ROOT/'receiver'
SOURCE=ROOT.parent/'nes-ff3-1050/client'

from build_nes_trace_replay import Code

def stripes(b,labels,program):
    # $7e:3d00 follows the client ($3ab4) and menu scratch ($3c00..3c11).
    # $3d18..3da7 holds up to three 48-byte columns in packet order.
    # Keep the menu overlay and its final literal $ff intact.
    c=Code(0x9a20)
    def hx(s):c.emit(*bytes.fromhex(s))
    def hook(start,end,label):
        start-=0x2000
        j=c.labels[label]
        code=bytes([0x22,j&255,j>>8,0])
        b[start:end-0x2000]=code+bytes([0xea])*(end-0x2000-start-4)
    c.label('clear')
    hx('a9 00 00 8f 00 3d 7e 9c 50 12 9c 52 12 6b')  # invalidate before every BEGIN
    assert b[0x4ab:0x4b1]==bytes.fromhex('9c50129c5212')
    hook(0x24ab,0x24b1,'clear')
    c.label('mark')
    # Arm only at the end of all 32 comparisons. Record the exact tail
    # cursor. A merged, pre-uploaded or partially consumed range falls back.
    hx('ad 50 12 8f 00 3d 7e a5 68 4a 8f 02 3d 7e a5 60 8f 04 3d 7e 6b')
    c.label('issue')
    # A=byte destination. Match one descriptor and its original full size.
    hx('48 8a 18 69 08 00 cf 00 3d 7e');c.branch(0xd0,'regular')
    hx('bf 00 40 7e 29 ff 7f c9 00 58');c.branch(0xd0,'regular')
    hx('bf 04 40 7e c9 00 06');c.branch(0xd0,'regular')
    hx('68 4a 18 6f 02 3d 7e 8f 06 3d 7e a9 18 3d 8d 02 43')
    hx('e2 20 a9 7e 8d 04 43 a9 81 8d 15 21')
    c.label('next')
    hx('ad 01 60');c.branch(0x30,'cancel')
    hx('c2 20 af 06 3d 7e 8d 16 21 1a 8f 06 3d 7e a9 30 00 8d 05 43')
    hx('e2 20 a9 01 8d 0b 42 ad 02 43 cf 04 3d 7e');c.branch(0x90,'next')
    hx('18');c.branch(0x80,'restore')
    c.label('cancel');hx('a9 01 8d 36 12 38')
    c.label('restore');hx('a9 80 8d 15 21 a9 7f 8d 04 43 c2 20 6b')
    c.label('regular');hx('68')
    assert b[0xbee:0xc09]==bytes.fromhex('4a8d1621bf00407e8d0243bf04407e8d0543e220a9018d0b42c220')
    c.emit(*b[0xbee:0xc09],0x18,0x6b)
    hook(0x2bee,0x2c09,'issue')
    # Carry aborts before any final display. Normal completion advances once.
    b[0xbf2:0xc09]=bytes.fromhex('b0388013')+bytes(19)

    # Preserve bank restoration and STOP between columns. The comparison
    # validates the installed target word and the actual DMA source separately.
    a=Code(0x3825)
    a.labels.update({name:addr&65535 for name,addr in labels.items() if name not in ('cell','damage','omit','four','column_written','service_col')})
    a.label('cell')
    a.long(0xbf,0x400000);a.emit(0x91,0x7a);a.long(0x9f,0x7e3d00)
    a.label('column_written')
    a.emit(0xd1,0x7a);a.branch(0xd0,'damage')
    a.long(0xdf,0x7e3d00);a.branch(0xd0,'damage')
    a.emit(*bytes.fromhex('e8e89818694000a8c90006'));a.branch(0x90,'cell')
    a.emit(0x86,0x60);a.branch(0x80,'service_col')
    a.label('damage');a.emit(0xab);a.jump('bad_packet')
    a.label('omit')
    a.absolute(0x4c,0x3777)
    a.emit(*bytes(42))  # keep the service and accepted entries in place
    a.label('service_col');a.emit(0xab);a.jump('column_service')
    a.label('checked');a.long(0x22,c.labels['mark']);a.jump('accepted')
    insert=a.finish()
    assert len(insert)<=0x188a-0x1825
    b[0x1825:0x188a]=insert.ljust(0x188a-0x1825,b'\x00')
    assert b[0x181c]==0x90 and b[0x1820]==0xb0
    for i in (0x181c,0x1820):b[i+1]=a.labels['omit']-(0x2000+i+2)
    b[0x18a1:0x18a3]=a.labels['checked'].to_bytes(2,'little')
    for key in ['cell','column_written','damage','omit','service_col','checked']:
        labels[key]=0x7e0000+a.labels[key]
    # Keep all relative branch distances when relocating the two exits.
    assert b[0x17dd:0x17e3]==bytes.fromhex('4ca3384caf27')
    # Validate packet geometry before changing coverage. Reject any
    # length other than 8 + 48*(1,2,3), including a crossing of column 31.
    c.label('width')
    hx('ad 0c 12 c9 38 00');c.branch(0xf0,'ok')
    hx('c9 68 00');c.branch(0xf0,'two')
    hx('c9 98 00');c.branch(0xd0,'bad')
    hx('e0 1e 00 60')
    c.label('two');hx('e0 1f 00 60')
    c.label('bad');hx('38 60')
    c.label('ok');hx('18 60')
    c.label('bound')
    hx('af 0c 00 40 c9 68 00');c.branch(0x90,'single')
    hx('e6 6a e6 6a')
    hx('c9 98 00');c.branch(0xd0,'single')
    hx('e6 6a e6 6a')
    c.label('single');hx('6b')
    hook(0x37fb,0x3808,'bound')
    assert b[0x178e:0x17a0]==bytes.fromhex('ad0c12c93800f00ac96800d045e01f00b040')
    b[0x178e:0x17a0]=b'\x20'+c.labels['width'].to_bytes(2,'little')+bytes.fromhex('b04d')+bytes([0xea])*13
    c.label('identity')
    c.emit(*b[0x176b:0x17dd]);hx('18 6b ea 38 6b ea')
    hook(0x376b,0x37e3,'identity')
    b[0x176f:0x17e3]=bytes.fromhex('b0034ca3384caf27')+bytes(108)
    labels['base']=c.labels['identity']+0x17a0-0x176b
    labels['bad_header']=c.labels['identity']+0x17e0-0x176b
    # Keep the comparison in WRAM and unroll eight words into the
    # reclaimed header space. Three passes cover every omitted column.
    d=Code(0x3777)
    d.emit(0xaa,0xa0,3,0)
    d.label('eight')
    for i in range(8):
        d.absolute(0xbd,0x5800+64*i);d.absolute(0xdd,0xd800+64*i);d.branch(0xd0,'fail')
    d.emit(*bytes.fromhex('8a18690002aa88'));d.branch(0xd0,'eight')
    d.absolute(0x4c,a.labels['service_col'])
    d.label('fail');d.absolute(0x4c,a.labels['damage'])
    loop=d.finish()
    assert len(loop)<=108
    b[0x1777:0x1777+len(loop)]=loop
    del labels['four']
    labels['eight']=0x7e0000+d.labels['eight']
    if CLIENT.name=='stripe06':
        # The same eight 16-bit comparisons in WRAM with a temporary DBR.
        # Preserve X, Y, the read-back cursor, and the STOP check every 16B.
        d=Code(0x359c)
        d.emit(*bytes.fromhex('aeda14 8b f47f7f abab'))
        for i in range(8):
            d.absolute(0xbd,0x6000+2*i);d.absolute(0xdd,0xe000+2*i);d.branch(0xd0,'mismatch')
        d.emit(0xab);d.absolute(0x4c,0x35ef)
        d.label('mismatch');d.emit(0xab);d.absolute(0x4c,0x3600)
        loop=d.finish()
        assert len(loop)<=83 and b[0x15ef]==0x8a
        b[0x159c:0x15ef]=loop.ljust(83,b'\xea')
    overlay=c.finish()
    assert program[0x1a20:]==b'\xff'*(7168-0x1a20) and len(overlay)<0x1e0
    return program[:0x1a20]+overlay+program[0x1a20+len(overlay):]

def receiver():
    program=bytes.fromhex((BOARD/'sink-program.hex').read_text())
    assert program[:5120]==bytes.fromhex((SOURCE/'sink-program.hex').read_text())[:5120]
    b=bytearray((SOURCE/'body.bin').read_bytes())
    labels=json.loads((SOURCE/'labels.json').read_text())
    def replace(label,end,old,new):
        i=labels[label]-0x7e2000
        j=labels[end]-0x7e2000
        a,z=bytes.fromhex(old),bytes.fromhex(new)
        assert len(a)==len(z) and b[i:j].count(a)==1
        b[i:j]=b[i:j].replace(a,z)
    # Reject 23-row sizes. The normal identity, target bank, overlap,
    # read-back and per-column STOP checks are unchanged.
    replace('column_identity','base','c93600f00ac96400','c93800f00ac96800')
    replace('base','bad_header','a9c005','a90006')
    replace('column_write','range_ready','c96400','c96800')
    replace('column_written','damage','c9c005','c90006')
    # Six groups of four comparisons, no three-row epilogue.
    replace('omit','four','a00500','a00600')
    a=labels['service_col']-0x7e2000-24
    assert b[a:a+3]==bytes.fromhex('bd0058')
    b[a:a+24]=bytes.fromhex('8016')+bytes(22)
    for old,new in [('a9c00d','a9000e'),('897f00','89ff00'),('a97f00','a9ff00'),('a9c005','a90006')]:
        replace('column_mark','group_wait912',old,new)
    if CLIENT.name!='receiver':program=stripes(b,labels,program)
    build(LOADER_SOURCE,CLIENT,bytes(b),labels,compact_mvn=True,minimum=2,short_pairs=True)
    info=json.loads((CLIENT/'build.json').read_text())
    assert info['physical_free_B']>=0
    h=CLIENT/'sink-program.hex'
    encoded=bytes.fromhex(h.read_text())
    assert len(encoded)==5120 and encoded[-64:]==program[5056:5120]
    h.write_text(''.join(f'{v:02x}\n' for v in encoded+program[5120:]),newline='\n')
    print('receiver free',info['physical_free_B'])

def board(path):
    shutil.copytree(BOARD,path)
    shutil.copyfile(CLIENT/'sink-program.hex',path/'sink-program.hex')

def stage(folder,mode):
    make(folder,mode,'F')
    src=folder/mode/'link/src'
    f=src/'nes_native_sink165.c'
    s=f.read_text()
    # Observe the existing last-display comparison before a word is replaced.
    # One runtime, like maps869. Reset to unknown for a non-inherited map.
    planner=src/'nes_planner211.c'
    p=once(planner.read_text(),'static void map_word185','uint32_t nes_changes1278;\nstatic void map_word185')
    p=once(p,'  p->map_dirty|=',"""  if((unsigned)(at-2048)<1536)nes_changes1278|=1u<<((at>>1)&31);
  p->map_dirty|=""")
    p=once(p,' if(!inherit)memset(p->map',""" nes_changes1278=inherit?0:UINT32_MAX;
 if(!inherit)memset(p->map""")
    planner.write_text(p)
    s=once(s,'static uint32_t compare869','extern uint8_t nes_board_id;\nextern uint32_t nes_changes1278;\nstatic uint32_t compare869')
    s=once(s,'    if (h->keep && same)',"""    if(nes_board_id==0x95){
        /* Called only after final display ACK and resident commit. */
        h->differing=h->keep?nes_changes1278:UINT32_MAX;
        h->keep=1;
        return;
    }
    if (h->keep && same)""")
    s=once(s,'h->differing | compare869(h,map)','h->differing | (nes_board_id==0x95?nes_changes1278:compare869(h,map))')
    s=once(s,'for (unsigned y=0;y<23;++y) out','for (unsigned y=0;y<(nes_board_id==0x95?24:23);++y) out')
    s=once(s,'if(mask==(UINT64_C(0x7fffff)<<32)', 'if(nes_board_id!=0x95 && mask==(UINT64_C(0x7fffff)<<32)')
    s=once(s,'  unsigned first=g++,count=1;',"""  if(g==32 && nes_board_id==0x95 && (uint32_t)(mask>>32)==0xffffffu &&
     !s->disable_column && s->serial>2 && maps869.keep && maps869.differing!=UINT32_MAX){
   /* Allow any previously emitted left-page rows. At the right boundary
    * require final scroll and row contents, including all 24 right rows. */
   if(!p->hdma_size || early==2)return true;
   uint16_t payload[52];
   unsigned n=right_packet869(&maps869,(const mapword869 *)(p->map+2048),s->serial,payload);
   if(n){
    if(!packet(s,early?26:10,2,2048,(const uint8_t *)payload,n))return false;
    s->map_next=56;s->map_pair683=false;
    return true;
   }
  }
  unsigned first=g++,count=1;""")
    s=once(s,'(p->map_dirty>>32)&0x7fffff','(p->map_dirty>>32)&(nes_board_id==0x95?0xffffffu:0x7fffffu)')
    if folder.name.startswith('B'):
        s=once(s,'if (bits!=1 && bits!=3) return 0;', 'if (bits!=1 && bits!=3 && !(nes_board_id==0x95 && bits==7)) return 0;')
        s=once(s,'uint16_t payload[52];','uint16_t payload[76];')
        s=once(s,'if((uint32_t)map && w && w->last[1]==2){','if((uint32_t)map && w && w->last[1]==2 && !(nes_board_id==0x95 && w->last[0]==10)){')
    f.write_text(s)
    for f in list(src.glob('nes_*.c'))+[src/'nes_runtime_board165.inc']:
        buf=f.read_bytes()
        for prefix in [b'debug',b'DEBUG',b'edition=',b'buf[1]=']:
            buf=buf.replace(prefix+b'1277',prefix+b'1278')
        f.write_bytes(buf)

if __name__=='__main__':
    if sys.argv[1] in ('receiver','fit') and len(sys.argv)>2:CLIENT=ROOT/sys.argv[-1]
    if sys.argv[1]=='receiver':receiver()
    elif sys.argv[1]=='fit':
        from time_nes_spi1277 import main as timing
        path=ROOT/(sys.argv[2]+"-inputs")
        board(path)
        timing(ROOT/sys.argv[2],path)
    else:
        for mode in sys.argv[2:]:stage(ROOT/sys.argv[1],mode)
