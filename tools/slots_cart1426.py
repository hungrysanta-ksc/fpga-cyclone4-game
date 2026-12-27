# SPDX-License-Identifier: MIT
"""Replay both snapshots from the same Astro Ninja Man slot on M36."""
from pathlib import Path
import shutil, struct, zlib
from intro_cart1425 import OUT as PRIOR, CARTS, CRC, rom, run, display

OUT = PRIOR.parent/'nes-window1426/slots'
CHECKS = {'a': (5, 0x44d8cb52), 'b': (4, 0x7ea35807)}


def state(letter):
    raw = (Path.home()/'Downloads'/f'0d8e4bb2-c0000-1{letter}-Astro Ninj.nsv').read_bytes()
    payload = raw[36:]
    assert len(payload)==21264 and zlib.crc32(payload)==CHECKS[letter][1]
    assert struct.unpack('<9I',raw[:36]) == (0x5353454e,1,CRC['astro'],0xc0000,1,len(payload),*CHECKS[letter],zlib.crc32(raw[:32]))
    return payload


def adapt(tb):
    cfg = ".wide(1'b1),.tv_small(1'b0),.tv_horizontal(1'b0),"
    for start in ('nes_probe core(', 'nes_rom_early service('):
        assert tb.count(start)==1
        tb = tb.replace(start, start+cfg)
    return tb.replace('%d %h %h %h %h','%d %b %h %h %h')


def replay(letter):
    key = 'slot'+letter
    games = {key: ('m36',CRC['astro'])}
    if not (OUT/'m36').exists():
        shutil.copytree(PRIOR/'astro/overlay/m36', OUT/'m36')
    payload = state(letter)
    if not (OUT/(key+'-pins.txt')).exists():
        run(key, OUT=OUT, GAMES=games, CARTS=CARTS, seed=lambda _:payload,
            rom=lambda _:rom('astro'),adapt=adapt,record_trace=True,buttons=1,pins_only=True)
    display(key,OUT=OUT,GAMES=games,edition=1426)
    log = (OUT/f'replay-1426-{key}-vsim.log').read_text(errors='replace')
    print(next(line for line in log.splitlines() if 'CAPTURE pins' in line),flush=True)


def pressure(tb):
    tb = adapt(tb)
    assert tb.count(".fill_request(1'b0)")==1
    tb = tb.replace(".fill_request(1'b0)",".fill_request(tracking && !fill_pending)")
    tb = tb.replace("reg fill_pending=0;", "reg tracking=0;reg fill_pending=0;")
    tb = tb.replace("reg tracking=0;\n", """
 integer transfers=0,bg_hold=0,cpu_hold=0;
 always @(posedge clk) if(tracking && !core_reset) begin
    if(fill_ready && !fill_pending)fill_pending<=1;
    if(fill_reply)begin
       if(fill_error || !fill_pending)$fatal(1,"tile return");
       fill_pending<=0;
       fill_index<=fill_index+1;
       transfers++;
    end
    if(core.core.sprite_wait && core.core.wait_eligible && core.core.bg_pattern_read)bg_hold++;
    if(core.core.sprite_wait && core.core.cpu_window)cpu_hold++;
    if(service.fault_trigger)$display("FAULT %h scanline=%0d dot=%0d",service.fault_context,line_no,dot);
 end
 """)
    return tb.replace('wait(complete); $display("PASS pin capture");',
                      '''wait(complete);
 if(cpu_reads<64 || !chr_reads || transfers<16)$fatal(1,"coverage %d",transfers);
 $display("TRAFFIC cpu=%0d chr=%0d fill=%0d bg_hold=%0d cpu_hold=%0d",cpu_reads,chr_reads,transfers,bg_hold,cpu_hold);
 $display("PASS pin capture");''')


def traffic(game):
    from test_cart1102 import seed
    root=OUT.parent/'traffic'
    if not (root/'m36').exists():
        shutil.copytree(OUT.parent/'astro/guard/m36',root/'m36')
    if game=='dx':
        key='dx1200'
        shutil.copyfile(PRIOR/'intro/primary'/(key+'.trace'),root/(key+'.trace'))
        data=seed(key,OUT=root)
        data[20]&=~8
        pinbase=PRIOR/'intro/overlay'
    else:
        key='slot'+game
        data=state(game)
        game='astro'
        pinbase=OUT
    games={key:('m36',CRC[game])}
    run(key, OUT=root, GAMES=games, CARTS=CARTS, seed=lambda _:data,rom=lambda _:rom(game),
        adapt=pressure,record_trace=True,buttons=0 if game=='dx' else 1,pins_only=True)
    display(key,OUT=root,GAMES=games,edition=1426)
    print(next(l for l in (root/(key+'-vsim.log')).read_text(errors='replace').splitlines() if 'TRAFFIC ' in l))
    assert (root/(key+'-pins.txt')).read_bytes()==(pinbase/(key+'-pins.txt')).read_bytes()


def limit(key):
    """Check a dense NMI after the slot was resumed on the reference emulator."""
    from test_cart1102 import seed
    from plan_cart1106 import fields, execute
    from arm_cart1426 import ARM
    root=OUT.parent/'traffic'
    source=OUT.parent/'survey'
    game='dx' if key.startswith('dx') else 'astro'
    data=seed(key,OUT=source)
    data[20]&=~8
    games={key:('m36',CRC[game])}
    if not (root/'m36').exists():
        shutil.copytree(OUT.parent/'astro/guard/m36',root/'m36')
    if not (root/(key+'-pins.txt')).exists():
        run(key,OUT=root,GAMES=games,CARTS=CARTS,seed=lambda _:data,rom=lambda _:rom(game),
            adapt=pressure,record_trace=True,buttons=129 if key.endswith('1298') else 1,pins_only=True)
    display(key,OUT=root,GAMES=games,edition=1426)
    log=(root/f'replay-1426-{key}-vsim.log').read_text(errors='replace')
    cap=next(l for l in log.splitlines() if 'CAPTURE pins' in l)
    print(cap,flush=True)
    if 'valid=1' in cap:
        records=fields(key,OUT=root,edition=1426)
        print(execute(PRIOR/'arm04','release',key,records,CARTS=CARTS,GAMES=games),flush=True)
        print(execute(ARM,'release',key,records,CARTS=CARTS,GAMES=games),flush=True)
