# SPDX-License-Identifier: MIT
"""Read the waveform select bits and feedback gain on each operator cycle."""
def feedback(body,rom):
    def fix(a,b):
        nonlocal body
        assert body.count(a)==1,a
        body=body.replace(a,b)
    # 7-bit phase modulation from the prior modulator sample, in the six
    # otherwise unused bits of the high phase byte. Preserve it in MAPRAM.
    fix('wire [2:0] sub={t[3],t[1],carrier};',"wire [2:0] sub=t==7 ? 3'd3 : {t[3],t[1],carrier};")
    fix('4,6,12,14:at=', '4,6,7,12,14:at=')
    fix('// GENERATE TABLES','''reg half_wave;
 reg [2:0] gain;
 reg [5:0] previous;
 wire [7:0] output_wave=(half_wave && wave[7]) ? 8'd0 : wave;
 // GENERATE TABLES
 '''+rom('feedback',7,[((v if v<32 else v-64)*4 >> (8-g)) if g else 0 for g in range(8) for v in range(64)],'{gain,previous}'))
    fix('11:phase[17:16]<=q[1:0];', '''8:begin half_wave<=carrier ? patch_byte[4] : patch_byte[3];gain<=patch_byte[2:0];end
   11:begin phase[17:16]<=q[1:0];previous<=q[7:2];end''')
    fix('19 ? next_env : phase[7:0];','''19 ? next_env :
      t==18 ? {output_wave[7:2],phase[1:0]} : phase[7:0];''')
    fix("carrier?modulation[6:0]:7'd0",'carrier?modulation[6:0]:feedback')
    fix('sum-{{3{wave[7]}},wave};else modulation<=wave;', 'sum-{{3{output_wave[7]}},output_wave};else modulation<=output_wave;')
    return body
