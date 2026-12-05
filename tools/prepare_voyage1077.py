"""Use the checkpoint controller's paused acknowledgement for mapper state I/O."""
import sys
from shutil import copytree

from prepare_voyage1073 import replace
from prepare_voyage1076 import OUT as BASE

OUT = BASE.parent/'nes-exrom1077'

def share_word(board):
    """Accept SPI restore bytes into the walker's existing 64-bit shifter."""
    def edit(name, pairs):
        path=board/name
        text=path.read_text()
        for old,new in pairs:
            text=replace(text,old,new)
        path.write_bytes(text.encode())

    edit('nes_checkpoint_spi.sv', [
        ('output wire selected,miso,', 'output wire state_push, output wire [7:0] state_byte, output wire selected,miso,'),
        (' reg [63:0] incoming_word;', ' reg [7:0] battery_input;'),
        ('assign stream_read=incoming_word;', 'assign stream_read=stream_write;'),
        (' wire [15:0] reply_index=', """ // Only pending restore data owns the walker shifter. The endpoint
 // still validates index, echo/mode and CRC before issuing stream_done.
 // rx_byte holds the assembled byte for the registered push edge.
 reg push_q;
 assign state_push=push_q;
 assign state_byte=rx_byte;
 always @(posedge clk) begin
   push_q<=!reset && !ss && !cs[1] && sk[1] && !last_sk && (&bit_no) &&
           ours && count>=4 && count<=11 && op==WORD_DATA && pending && reading;
 end
 wire [15:0] reply_index=""" ),
        ('incoming_word<=0;', 'battery_input<=0;'),
        ('incoming_word[49:48]', 'stream_write[49:48]'),
        ('bat_data<=incoming_word[7:0]', 'bat_data<=battery_input'),
        ('incoming_word<={in_byte,incoming_word[63:8]};',
         'if(count==4 && op==BAT_WR) battery_input<=in_byte;')])
    edit('nes_rom_loader.sv', [
        (' wire to_ready=', """ // Decode the isolated END command before the receive-state/length test.
 (* keep *) wire end_only=!commands_blocked && !load_begin && load_end && !start && !stop && !load_valid;
 wire to_ready="""),
        ('phase[RECEIVE] && !fault && !commands_blocked && !load_begin && !start &&\n                   !stop && load_end && !load_valid && count_complete',
         'phase[RECEIVE] && count_complete && !fault && end_only')])
    edit('nes_live_joint.sv', [
        (' wire [63:0] stream_read,stream_write;', ' wire state_push; wire [7:0] state_byte;\n wire [63:0] stream_read,stream_write;'),
        ('state_port(.boot_hold', 'state_port(.state_push(state_push),.state_byte(state_byte),.boot_hold')])
    edit('nes_probe.sv', [
        (' output wire [63:0] stream_write,', ' input wire state_push, input wire [7:0] state_byte,\n output wire [63:0] stream_write,'),
        ('.SAVE_out_Dout(stream_read)', '.state_push(state_push),.state_byte(state_byte),.SAVE_out_Dout(stream_read)')])
    edit('rtl/nes.v', [
        ('input  [63:0] SAVE_out_Dout,', 'input state_push, input [7:0] state_byte,\n\tinput  [63:0] SAVE_out_Dout,'),
        ('.bus_out_Dout           (SAVE_out_Dout)', '.state_push(state_push),.state_byte(state_byte),.bus_out_Dout           (SAVE_out_Dout)')])
    edit('rtl/savestates.vhd', [
        ('      bus_out_Dout            : in', '      state_push : in std_logic;\n      state_byte : in std_logic_vector(7 downto 0);\n      bus_out_Dout            : in'),
        ('size_header when state=header_issue or state=header_wait else',
         "size_header when writing_core='0' and (state=header_issue or state=header_wait) else"),
        ('            end case;', """            end case;
            -- No byte reaches the live core until the SPI word commits.
            if state_push='1' then word_data <= state_byte & word_data(63 downto 8); end if;"""),
        ('                        word_data <= bus_out_Dout;', '                        -- The checked bytes are already in word_data.'),
        ("if writing_core='1' then word_data <= bus_out_Dout; state <= byte_begin;",
         "if writing_core='1' then state <= byte_begin;")])

def prepare(target):
    if target == 'board':
        dst = OUT/'board'
        copytree(BASE/'board', dst, dirs_exist_ok=True)
        nes = dst/'rtl/nes.v'
        src = replace(nes.read_text(), '.paused            (freeze_clocks),',
                      '.paused            (corepause_active_delay),')
        nes.write_bytes(src.encode())
        share_word(dst)
    else:
        assert target in ('debug','release')
        dst = OUT/target/'link'
        copytree(BASE/target/'link', dst, dirs_exist_ok=True)
        if target == 'debug':
            for name in ('nes_menu_diagnostic.c','nes_checkpoint112.c','nes_budget210.c'):
                p = dst/'src'/name
                s = p.read_text()
                assert '1076' in s
                p.write_bytes(s.replace('1076','1077').encode())

if __name__ == '__main__':
    prepare(sys.argv[1])
