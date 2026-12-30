# SPDX-License-Identifier: MIT
"""Enable a time multiplexed 16-level VRC7 envelope in the compact synth."""
def envelope(body):
    def fix(a,b):
        nonlocal body
        assert body.count(a)==1,a
        body=body.replace(a,b)
    fix('wire [2:0] sub={~t[2],t[1],carrier};','wire [2:0] sub={t[3],t[1],carrier};')
    fix('4,6:at=', '4,6,12,14:at=')
    fix('reg [4:0] key;', 'reg [5:0] key;')
    fix('key<=q[4:0]', 'key<=q[5:0]')
    fix('5:ratio<=patch_byte[3:0];','5:begin ratio<=patch_byte[3:0];sustaining<=patch_byte[5];end')
    fix('wire active=', '''// Stored amplitude rises during attack, falls to the sustain level,
 // then either holds or follows the release rate. Rates are approximate.
 reg [11:0] count;
 reg sustaining;
 reg [7:0] ar_dr,sl_rr;
 reg [5:0] env;
 wire [3:0] amplitude=env[3:0];
 wire attack=key[4] && (!env[5] || !env[4]);
 wire [3:0] rate=attack ? ar_dr[7:4] :
   !key[4] ? (key[5] ? 4'd5 : sustaining ? sl_rr[3:0] : 4'd7) :
   ((~amplitude)<sl_rr[7:4]) ? ar_dr[3:0] : sustaining ? 4'd0 : sl_rr[3:0];
 wire [11:0] rate_clock=attack ? count : {count[9:0],2'b00};
 wire [11:0] mask=12'hfff >> rate;
 wire pulse=(|rate) && !(|(mask & (attack ? count : {2'b00,count[11:2]}))) && (attack || count[1:0]==0);
 wire [3:0] after_attack=(&rate || &amplitude) ? 4'd15 : amplitude+pulse;
 wire [3:0] next_amp=attack ? after_attack : amplitude-(pulse && |amplitude);
 wire [7:0] next_env={2'b00,key[4],key[4] && (&next_amp || !attack),next_amp};
 wire [4:0] atten={1'b0,level}+{1'b0,~amplitude};
 wire active=''')
    fix('t<=18)mem[at]<=phase[7:0];','t<=19)mem[at]<=t==19 ? next_env : phase[7:0];')
    fix('tick<=0;sum<=0;sample<=0;','tick<=0;sum<=0;sample<=0;count<=0;')
    fix('12:phase<=phase+increment[19:2];','12:begin phase<=phase+increment[19:2];env<=q[5:0];end')
    fix('13:begin angle<=phase[17:11]+(carrier?modulation[6:0]:7\'d0);attenuation<=key[4]?level:15;end', '''13:begin
    angle<=phase[17:11]+(carrier?modulation[6:0]:7'd0);
    ar_dr<=patch_byte;
    attenuation<=atten[4] ? 15 : atten[3:0];
   end
   15:sl_rr<=patch_byte;''')
    fix('sample<=sum;sum<=0;', 'sample<=sum;sum<=0;count<=count+1\'b1;')
    return body
