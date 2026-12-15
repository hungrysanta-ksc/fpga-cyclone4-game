/* SPDX-License-Identifier: MIT */
/* The caller owns the capture source. Its callback fills at most one raw
 * record and returns the length, zero at a clean end or >256 on failure. */
typedef unsigned (*nes_next1245)(void *, uint8_t *, unsigned);

bool recover1245(struct recovery1244 *s, nes_window184_transfer fn,
                 bool (*guard)(void *), void *ctx, unsigned limit,
                 nes_next1245 next) {
 if (!next || !restart1244(s,fn,guard,ctx,limit)) return false;
 for (;;) {
  uint8_t record[256];
  if (!guard(ctx)) return fail(&s->window,2);
  unsigned n=next(ctx,record,sizeof record);
  if (!n) {
   if (s->sequence || !s->previous[0] || !s->previous[1]) return fail(&s->window,1);
   return true;
  }
  if (!packet1244(s,record,n)) return false;
 }
}
