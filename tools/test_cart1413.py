# SPDX-License-Identifier: MIT
"""Local NMI snapshots -> native save, STOP in restore, reload, deterministic replay."""
import sys,struct,shutil,traceback
from play_cart1413 import OUT,rom
from arm_cart1413 import GAMES
from test_cart1102 import run,seed
TRIAL=dict(dds='mxr05',metal='mxr05',dds2='n19e',ff='w04',madara='v26c',ten='cool02',ast='../nes-window1334/trial02')
BITS=dict(dds=(18,18),metal=(19,18),dds2=(19,18),ff=(20,13),madara=(18,18),ten=(20,16),ast=(18,13))

def setup(game,key,root,cap):
    trace=root/(key+'.trace')
    meta,data=trace.read_bytes().split(b'\n',1)
    if game=='ff':
        key='dqk'
        shutil.copyfile(trace,root/'dqk.trace')
    state=seed(key,OUT=root)
    state[20]&=~8
    def wd(i,v):struct.pack_into('<Q',state,i*8,v)
    if game=='ast':
        ctrl,c0,c1,p=map(int,meta.split()[19:23])
        wd(33,ctrl|(c0<<5)|(c1<<10)|(p<<15)|(16<<20))
        def adapt(tb):
            for port in ('nes_probe core(', 'nes_rom_early service('):
                tb=tb.replace(port,port+".ms_small(1'b1),")
            return tb
    elif game in ('dds','metal'):
        del state[4880:8976]
        wd(0,4292<<32)
        def adapt(tb):
            from test_boards1348 import config
            vertical=game=='metal'
            tb=config(tb,'192' if vertical else '195')
            tb=tb.replace('nes_probe core(',f"nes_probe core(.mx_v(1'b{int(vertical)}),")
            tb=tb.replace('reader(',f"reader(.mx_short(1'b{int(not vertical)}),")
            if not vertical:tb=tb.replace('ca<262144','ca<524288')
            return tb
    elif game=='ff':
        v={a:d for _,a,d in struct.iter_unpack('<HHB',(cap/'events').read_bytes())}
        wd(33,sum((v.get(a+0x5100,0)&mask)<<offset for a,offset,mask in
            [(0,0,3),(2,2,3),(3,4,3),(4,6,3),(5,8,255),(20,16,255),(21,24,255),
             (22,32,255),(23,40,255),(19,48,3),(259,50,255)])|((v.get(0x5204,0)>>7)<<58))
        assert struct.unpack_from('<I',data,4384)==(32768,)
        state[1761*8:]=data[4388:4388+32768]
        wd(0,11714<<32)
        def adapt(tb):
            from replay_cart1088 import TESTS
            for port in ('nes_probe core(', 'nes_rom_early service('):
                tb=tb.replace(port,port+".mu_small(1'b0),")
            mem=(TESTS/'sxrom_sram1065.svh').read_text()
            mem+="\nwire [7:0] sx_out;wire sx_drive;assign sx_data=sx_drive?sx_out:8'bz;\n"
            ports='.sx_addr(sx_addr),.sx_oe(sx_oe),.sx_we(sx_we),.sx_data(sx_data),.sx_out(sx_out),.sx_drive(sx_drive),'
            tb=tb.replace(' nes_checkpoint_memory #',mem+' nes_checkpoint_memory #').replace(' mem(.clk(clk)', ' mem('+ports+'.clk(clk)')
            tb=tb.replace('repeat(44000)@(negedge clk);','wait(init_done);repeat(5)@(negedge clk);')
            tb=tb.replace('repeat(5200000)','repeat(10500000)').replace('2785','5857').replace('5570','11714')
            tb=tb.replace('reg tracking=0;', '''reg tracking=0;
 integer split_events=0;
 always @(posedge clk)if(tracking && core.core.mapper_irq && ce && dot==5)split_events++;
 ''').replace('$display("PASS SAVE', '''$display("MMC5 IRQ samples=%d",split_events);
 $display("PASS SAVE''')
            return tb.replace('if(loads!=WORDS)', '''
  if(core.core.multi_mapper.cartridge.regs[59:0]!==checkpoint[33][59:0])
    $fatal(1,"bank or IRQ mismatch");
  for(int k=0;k<32768;k++)
   if(sx_memory[k]!==checkpoint[WORDS-4096+k/8][8*(k%8)+:8])$fatal(1,"wrong battery %d",k);
  if(loads!=WORDS)''')
    else:raise ValueError(game)
    return key,state,adapt

def replay(case):
    if case=='irq5':
        from loader_cart1102 import run as simulate
        from pathlib import Path
        work=OUT/TRIAL['ff']
        return simulate('irq5',work/'m5f','mmc5_cart1413',Path(__file__).with_name('mmc5_cart1413.sv').read_text(),
                        'cart_nrom',OUT=work)
    if case=='boot26':
        from loader_cart1102 import loader
        return loader('v26',OUT=OUT/TRIAL['madara'],CARTS={'v26':(0xc0,18,18,1)})
    if case=='boot268':
        from check_cool_cart1413 import boot268
        return boot268(OUT/TRIAL['ten'])
    if case=='boot5':
        from test_boards1338 import boot,TREE
        dest=OUT/TRIAL['ff']
        if not (dest/TREE).exists():shutil.copytree(dest/'m5f',dest/TREE)
        return boot(dest,'m5',banked=True)
    if case.startswith('mx-'):
        from test_boards1348 import boot,TREE
        dest=OUT/TRIAL['dds']
        if not (dest/TREE).exists():shutil.copytree(dest/'mxr',dest/TREE)
        return boot(dest,case[3:],extra=True)
    if case=='palette':
        from check_cool_cart1413 import palette
        from replay_cart1088 import BIN
        return palette(OUT/'cool-palette2',BIN)
    if case=='n19':
        from n19test_cart1413 import rtl
        return rtl(TRIAL['dds2'])
    if case=='v26':
        from seed_v26_cart1413 import unit
        return unit(OUT/TRIAL['madara']/'v26',OUT)
    game,stamp,folder=case.split(':')
    root=OUT/folder
    root.mkdir(exist_ok=True)
    key=game+stamp
    chip,name,words=GAMES[game]
    cap=OUT/'ref'/key
    tree='mx195u' if name=='mxr' else name
    if not (root/tree).exists():shutil.copytree(OUT/TRIAL[game]/name,root/tree)
    raw=(cap/'state').read_bytes()
    (root/(key+'.trace')).write_bytes((raw if game=='ff' else raw[:-1024])+b'\x89PNG')
    if game in ('dds2','ten','madara'):
        from importlib import import_module
        mod=import_module('seed_'+dict(dds2='n19',ten='cool',madara='v26')[game]+'_cart1413')
        state=mod.seed(key,OUT=root)
        adapt=mod.adapt
    else:
        key,state,adapt=setup(game,key,root,cap)
    assert len(state)==words*8
    run(key,OUT=root,GAMES={key:(tree,0)},CARTS={tree:(chip,*BITS[game],1)},
        seed=lambda _:state,rom=lambda _:rom(game),adapt=adapt,record_trace=True,buttons=0)

if __name__=='__main__':
    bad=[]
    for case in sys.argv[1:]:
        print('BEGIN',case,flush=True)
        try:
            replay(case)
            print('PASS',case,flush=True)
        except Exception:
            traceback.print_exc()
            bad.append(case)
    if bad:raise SystemExit(str(bad))
