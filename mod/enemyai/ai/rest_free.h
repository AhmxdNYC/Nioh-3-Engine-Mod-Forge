// rest_free.h - somebody the mod wants to change (jailer.h, boss_swap.h) stands in the open field while you rest beside him: his place is freed, so that he really changes with that rest.
// Why (user 2027-01-02 09:02: Shift+U, two rests at a shrine 50 m from the bridge in Heian, still Onryoki): a rest never builds anew who stands there. The game's rest (6B2D0427: 4ACF58) asks 6F55C0 for every placement with a
// body, and that one puts the SAME body back to its place and its full Life; it does not compare him with the row, so the other character we want to write waits until he is gone. He only goes when you walk far enough away:
// that is why it worked at 09:04:46, after he had left the area.
// How: one second after you kneel, the game has put everybody back by then, his body goes by the game's own despawn queue (common/boss_spawn.h ActorDelete says why never directly), as if you had walked away: no kill, no drops,
// no record. The queue is emptied at the start of the next frame, and in that same frame the game would build the old one again from files it still has (EE322F: first every man's own step 1F40E4, then 1A16DC). Both leave a man alone
// whose byte +111 is set, so it is set for that one frame or two and taken back as soon as the other character is written (RfEnd), or after a second.
// Only in the open field, while you kneel, never in co-op or a load, and only who has not noticed you and has his full Life; one try for each rest. Everybody else changes as before, when you have been away.
// Tests: tests/ai/rest_free_test.c, with the real swap on a stand-in of the game's rest.
#pragma once
#define RF_N 24
#define RF_FROM 1000u    // ms after you kneel: the game deals 0.7 s after it (rest.h)
#define RF_TO 8000u
#define RF_MAX 1000u     // so long at the most a man is left alone
static int RfMay(int field, int kneels, unsigned ms, int aware, uint64_t hp, uint64_t max) { return field && kneels && ms >= RF_FROM && ms <= RF_TO && !aware && max && hp == max; }
#ifndef RX_PURE_ONLY
typedef struct { uint64_t w; uint32_t pid; int rest, held; ULONGLONG t; } RfOne;
static RfOne g_rf[RF_N]; static int g_rf_now, g_rf_sum;   // g_rf_now: somebody's place is free this frame: the lists are walked at once
static int RfField(void) { return g_ps_known && !(uint32_t)g_ps_place && !AiSession() && !AiLoading(); }
static void RfAsk(uint64_t w, uint32_t pid) {   // somebody else should stand there, and he still does. From inside a __try of the caller
    const ULONGLONG now = GetTickCount64(); if (!g_rest.n || now - g_rest.t > RF_TO || now - g_rest.t < RF_FROM || !Grva(0x681E9C)) return;
    RfOne* f = 0; for (int i = 0; i < RF_N; ++i) { if (g_rf[i].w == w && g_rf[i].rest == g_rest.n) return; if (!f && !g_rf[i].held && g_rf[i].rest != g_rest.n) f = &g_rf[i]; } if (!f) return;
    const uint64_t body = *(volatile uint64_t*)w; uint64_t hp = 0, mx = 0; if (!body || *(volatile uint8_t*)(w + 0x111) || !ActorHp(body, &hp, &mx)) return;
    if (!RfMay(RfField(), g_rest.act == 0x2332u || g_rest.act == 0x2333u, (unsigned)(now - g_rest.t), RxAwareRead(body), hp, mx)) return;
    f->w = w; f->pid = pid; f->rest = g_rest.n; f->t = now; f->held = 1; *(volatile uint8_t*)(w + 0x111) = 1; ((void (*)(uint64_t))GrFn(0x681E9C))(body); ++g_rf_sum; }
static void RfTick(void) {   // every frame before JoTick
    g_rf_now = 0; for (int i = 0; i < RF_N; ++i) { uint64_t b = 1; if (g_rf[i].held && Rd64(g_rf[i].w, &b) && !b) g_rf_now = 1; } }
static __attribute__((noinline)) void RfEnd(void) {   // after BsTick: whose place was free has been changed this frame
    int done = 0, kept = 0; const ULONGLONG now = GetTickCount64();
    for (int i = 0; i < RF_N; ++i) { RfOne* f = &g_rf[i]; if (!f->held) continue;
        __try { const int same = *(volatile uint32_t*)(f->w + 0x20) == f->pid; if (same && *(volatile uint64_t*)f->w && now - f->t < RF_MAX) continue; f->held = 0; if (same) { *(volatile uint64_t*)f->w ? ++kept : ++done; *(volatile uint8_t*)(f->w + 0x111) = 0; } } __except (EXCEPTION_EXECUTE_HANDLER) { f->held = 0; } }
    if (done || kept) Log("REST: %d who stood here during your rest made room for somebody else%s", done, kept ? " (some did not go: they change when you have been away)" : ""); }
#endif
