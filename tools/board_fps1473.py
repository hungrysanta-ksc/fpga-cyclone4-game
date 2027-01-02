# SPDX-License-Identifier: MIT
"""Limit aliasing of two-field sprite blinks in captured frames."""
from unittest.mock import patch
from prepare_boards1311 import edit
from rtl_fps1472 import OUT as BASE
from shutil import copytree
import sai_cart1425
OUT=BASE.parent/'nes-window1473'


def phase(k):
    root=OUT/'active'/k
    root.parent.mkdir(parents=True,exist_ok=True)
    if k=='f7u':
        with patch.multiple(sai_cart1425,BASE=BASE/'compact'/k,OUT=OUT):
            p=sai_cart1425.prepare('phase')
        p.rename(root)
        edit(root/'nes_live_joint.sv',('reg [2:0] same;', 'reg [1:0] same;'),
             ('Distances 5..8','Distances 2..8'),('delta>=5 && delta<=11','delta>=2 && delta<=14'))
    elif k=='vrc6':
        copytree(BASE/'active'/k,root)
        edit(root/'nes_live_joint.sv',('Distances 4..8','Distances 2..8'),('delta>=4 && delta<=12','delta>=2 && delta<=14'))
    else:raise ValueError(k)


def shared(k):
    root=OUT/'shared'/k
    copytree(OUT/'active'/k,root)
    direct=(root/'nes_direct206.sv').read_text()
    assert '.frame_owned(lease_valid),.geometry_valid(lease_valid)' in direct
    assert 'wire lease=frame_owned&&geometry_valid&&immutable;' in (root/'nes_source_tile192.sv').read_text()
    edit(root/'nes_capture_lease201.sv',
         ('reg capturing;reg [31:0] capture_epoch;reg [15:0] capture_generation;',
          """// A concurrent capture is legal only in the same immutable ROM
 // epoch as the outstanding display. Keep both generation tokens.
 // captured_epoch has no consumer until lease_valid.
 reg capturing;reg [15:0] capture_generation;"""),
         ('wire capture_ok=immutable&&capture_epoch==live_epoch;', 'wire capture_ok=immutable&&captured_epoch==live_epoch;'),
         ('(waiting_display&&(!immutable||captured_epoch!=live_epoch));','(waiting_display&&!capture_ok);'),
         ('capture_epoch<=0;capture_generation<=0;','capture_generation<=0;'),
         ("capturing<=1;capture_epoch<=live_epoch;capture_generation<=frame_generation+16'd1;",
          """capturing<=1;
     if(!waiting_display)captured_epoch<=live_epoch;
     capture_generation<=frame_generation+16'd1;"""),
         ('waiting_display<=1;captured_epoch<=capture_epoch;','waiting_display<=1;'))


def serial():
    root=OUT/'serial/vrc6'
    copytree(OUT/'shared/vrc6',root)
    spi=root/'nes_rom_spi.sv'
    code=spi.read_text()
    spi.write_bytes((code[:code.index(' function automatic [7:0] crc_byte')]+code[code.index(' endfunction')+12:]).encode())
    # Same CRC state after each complete byte as the former byte-wide
    # implementation. Short packets are rejected by bit and byte counts.
    edit(spi,('assign check_address=check_next;', 'assign check_address=check_request_tag;'),
        ("shift<=incoming;bit_count<=bit_count+1'b1;", """shift<=incoming;bit_count<=bit_count+1'b1;
    if(byte_count<6)crc<={crc[6:0],1'b0} ^ ((crc[7]^mosi_sync[1]) ? 8'h07 : 8'h00);"""),
        ('     if(byte_count<6)crc<=crc_byte(crc,incoming);',''))


def shift():
    root=OUT/'shift/vrc6'
    copytree(OUT/'shared/vrc6',root)
    # A 56-bit snapshot is consumed once, MSB first. Drop both indexed
    # multiplexers. Queueing, edge selection and trace replies are unchanged.
    for kind in ('run_observer134','screen_status151'):
        path=root/('nes_'+kind+'.sv')
        code=path.read_text()
        run=kind.startswith('run')
        begin=code.index(' reg [7:0] '+('reply;' if run else 'status_byte;'))
        finish=code.index(' always @(posedge clk or posedge reset)' if run else ' wire milestone=',begin)
        if run:begin=code.index(' always @* begin',begin)
        code=(code[:begin]+code[finish:]).replace(' reg [7:0] reply;','')
        path.write_bytes(code.encode())
        edit(path,(('reply' if run else 'status_byte')+'[7-bit_count]',"(byte_count>=1 && byte_count<=7 && snapshot[55])"),
             ("shift<=incoming;bit_count<=bit_count+1'b1;", """shift<=incoming;bit_count<=bit_count+1'b1;
     if(byte_count>=1 && byte_count<=7""" + (" && !pad_pending[1]" if run else "") + """)
      snapshot<={snapshot[54:0],1'b0};"""))


def hold():
    root=OUT/'hold/vrc6'
    copytree(OUT/'shift/vrc6',root)
    # A pad page is loaded two clocks later. On a coincident fall the
    # prior unshifted snapshot MSB was still visible for this one edge.
    edit(root/'nes_run_observer134.sv',
         ('reg miso_hold;', 'reg miso_hold,prior_msb;'),
         ('pad_pending<=0;samples<=0;', 'pad_pending<=0;prior_msb<=0;samples<=0;'),
         ('if(pad_pending[1])snapshot<=','if(pad_pending[1])prior_msb<=0;\n   if(pad_pending[1])snapshot<='),
         ('else case(incoming)','else begin prior_msb<=1;case(incoming)'),
         ('       endcase','       endcase end'),
         ('byte_count<=7 && snapshot[55]', 'byte_count<=7 && ((|pad_pending)?prior_msb:snapshot[55])'))


def monitor():
    # The physical bus stays untouched. Observe its synchronized drive
    # qualifier and the synced core reset separately under both CDC bounds.
    import prepare_fps1416 as ref
    with patch.multiple(ref,TREE='vrc6',DIAG=OUT/'diag',RTL=OUT/'hold',FINAL=OUT/'monitor'):
        ref.final()
        ref.sync(OUT/'monitor')
    edit(OUT/'monitor/vrc6/fitter-guidance.sdc',('|drive_sync[0]','|disable_sync[0]'))


def address():
    root=OUT/'address/vrc6'
    copytree(OUT/'monitor/vrc6',root)
    # The old SDC only budgeted CE/OE. Limit the routed address launch
    # as well. Keep the separate 17-edge address+74ns+capture test.
    with (root/'board.sdc').open('a',newline='\n') as f:
        f.write('\nset_max_delay 18.0 -from [all_registers] -to [get_ports {ROM_ADDR*}]\n')


if __name__=='__main__':
    for k in ('f7u','vrc6'):
        phase(k)
        shared(k)
    serial()
    shift()
    hold()
    monitor()
    address()
