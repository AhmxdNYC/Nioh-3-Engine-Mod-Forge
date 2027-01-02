// rest_free_test.c - the real enemyai.c on a stand-in of the game's list of placements and of its frame: a rest beside a swapped boss really brings the other one (ai/rest_free.h; user 2027-01-02 09:02, Nue on the bridge).
#include <windows.h>
#include <stdio.h>
#include <stdint.h>
#include "../../../common/gamerva.h"
static uintptr_t TestRva(uintptr_t rva);
#define Grva TestRva
#define GrFn(r) ((void*)(B + TestRva(r)))
#include "../../enemyai.c"
#undef Grva
static int fails;
#define CK(c) do { if (!(c)) { printf("FAIL line %d: %s\n", __LINE__, #c); ++fails; } } while (0)
static uint64_t g_mgr;
static uintptr_t TestRva(uintptr_t rva) { return rva == 0x45B9E40 ? (uintptr_t)&g_mgr - B : rva == 0x1C1DF80 ? 0x1000 : rva == 0x681E9C ? 0x2000 : rva == 0x27E788 ? 0x2100 : 0; }
static int Has(uint32_t c) { return c != 0; }
enum { N = 4 };
static uint8_t row[N][0x138], man[N][0x200], body[N][0xB000], hp[N][0x100], ai[N][0x80]; static uint64_t list[N * 2], reg[2], c0[16], cm; static int s_aware[N], s_queued, s_stuck; static uint64_t s_q[8];
#define U32(p, o) (*(uint32_t*)((p) + (o)))
#define U64(p, o) (*(uint64_t*)((p) + (o)))
static void Queue(uint64_t b) { if (s_queued < 8) s_q[s_queued++] = b; }
static uint8_t Aware(uint64_t a, uint32_t p) { (void)p; for (int k = 0; k < N; ++k) if (a == (uint64_t)ai[k]) return (uint8_t)s_aware[k]; return 0; }
static void Jump(uint8_t* at, void* to) { at[0] = 0x48; at[1] = 0xB8; *(uint64_t*)(at + 2) = (uint64_t)to; at[10] = 0xFF; at[11] = 0xE0; }
static void Stand(int k) { memset(body[k], 0, sizeof body[k]); U32(body[k], 0) = U32(row[k], 4) << 4; U64(body[k], 0x3A0) = (uint64_t)hp[k]; U64(body[k], 0x3B0) = (uint64_t)ai[k]; U64(hp[k], 0x50) = U64(hp[k], 0x58) = 1000; U64(man[k], 0) = (uint64_t)body[k]; man[k][0x118] = 1; man[k][0x52] = 2; }
static void Put(int k, uint32_t pid, uint32_t chr) { memset(row[k], 0, sizeof row[k]); memset(man[k], 0, sizeof man[k]); U32(row[k], 0) = pid; U32(row[k], 4) = chr; U32(row[k], 0x64) = 7; U64(man[k], 0x18) = (uint64_t)row[k]; U32(man[k], 0x20) = pid; U32(man[k], 0x28) = chr;
    ((uint32_t*)&list[k * 2])[0] = pid; list[k * 2 + 1] = (uint64_t)man[k]; s_aware[k] = 0; Stand(k); }
static uint32_t Is(int k) { return U64(man[k], 0) ? U32(body[k], 0) >> 4 : 0; }   // who really stands there
// one frame of the game: the queue, every man's own step, then who is missing is built from the files of man +28. All are near; the files are always there, as they are right after he went
static void Frame(void) {
    if (!s_stuck) { for (int q = 0; q < s_queued; ++q) for (int k = 0; k < N; ++k) if (U64(man[k], 0) == s_q[q]) U64(man[k], 0) = 0; s_queued = 0; }
    for (int k = 0; k < N; ++k) if (!man[k][0x111] && man[k][0x52] == 2 && !U64(man[k], 0)) man[k][0x118] = man[k][0x52] = 0;
    for (int k = 0; k < N; ++k) if (!man[k][0x111] && !man[k][0x52]) { CK(U32(row[k], 4) == U32(man[k], 0x28)); Stand(k); }
    RfTick(); JoTick(); BsTick(); RfEnd(); }
static void Kneel(void) { g_rest.act = 0x2332; ++g_rest.n; g_rest.t = GetTickCount64(); for (int k = 0; k < N; ++k) if (U64(man[k], 0)) U64(hp[k], 0x58) = U64(hp[k], 0x50); }   // as the game: the same body, full Life
static void Later(unsigned ms) { g_rest.t = GetTickCount64() - ms; }
static void Frames(void) { for (int i = 0; i < 6; ++i) { Sleep(60); Frame(); } }
static int Held(void) { int n = 0; for (int k = 0; k < N; ++k) n += man[k][0x111]; return n; }
int main(void) {
    InitializeCriticalSection(&g_logcs); uint8_t* img = (uint8_t*)VirtualAlloc(0, 0x10000, MEM_RESERVE | MEM_COMMIT, PAGE_EXECUTE_READWRITE); CK(img != 0); B = (uintptr_t)img; img[0x1000] = 0xC3; Jump(img + 0x2000, Queue); Jump(img + 0x2100, Aware); g_bs_has = Has;
    uint32_t jp = 0, jw = 0, jn = 0; for (int i = 0; i < JO_N && !jp; ++i) if (!N3ChrDlcMask(kJo[i].now)) { jp = kJo[i].pid; jw = kJo[i].was; jn = kJo[i].now; }
    reg[0] = (uint64_t)list; reg[1] = N; c0[9] = (uint64_t)reg; cm = (uint64_t)c0; g_mgr = (uint64_t)&cm;
    // Gozuki of the field (Bakumatsu part 1 -> Ibaraki Doji, no DLC), a Jailer Oni, a boss of a mission, somebody else
    Put(0, 4013495, 665148); Put(1, jp, jw); Put(2, 574585, 264763); Put(3, 777, 665148); g_ps_known = 1; g_ps_place = 0x9600000000ull; g_ai_mode = 0; g_bs_on = 1; g_am_state = 1;
    Frames(); CK(Is(0) == 665148 && Is(1) == jw && !s_queued && !Held());                                   // Shift+U: nobody changes before your eyes
    Kneel(); Frames(); CK(Is(0) == 665148 && !s_queued);                                                     // the first second: the game still deals
    Later(1100); Frames(); CK(Is(0) == 894462 && Is(1) == jn && !Held() && !s_queued);                       // and now they are changed
    CK(U32(row[0], 0x64) == 0 && Is(2) == 264763 && Is(3) == 665148 && g_rf_sum == 2);                       // the mission's boss and everybody else: never touched
    g_am_state = 0; Frames(); CK(Is(0) == 894462); Kneel(); Later(1100); Frames(); CK(Is(0) == 665148 && Is(1) == jw && U32(row[0], 0x64) == 7 && !Held());   // off again: the same way back
    g_am_state = 1; const int sum = g_rf_sum;
    Kneel(); Later(1100); s_aware[0] = s_aware[1] = 1; Frames(); CK(Is(0) == 665148 && g_rf_sum == sum); s_aware[0] = s_aware[1] = 0;   // he has noticed you
    Kneel(); Later(1100); U64(hp[0], 0x58) = U64(hp[1], 0x58) = 500; Frames(); CK(g_rf_sum == sum);          // hurt: a fight
    Kneel(); Later(1100); g_rest.act = 5; Frames(); CK(g_rf_sum == sum);                                     // you are up again
    Kneel(); Later(1100); g_ps_place = 0x9600001234ull; Frames(); CK(g_rf_sum == sum); g_ps_place = 0x9600000000ull; Kneel(); Later(1100); g_ps_known = 0; Frames(); CK(g_rf_sum == sum); g_ps_known = 1;   // a mission, or not known
    Kneel(); Later(1100); U32(row[1], 0x1A) = 3; man[0][0x111] = 1; Frames(); CK(g_rf_sum == sum && man[0][0x111] == 1); man[0][0x111] = 0; U32(row[1], 0x1A) = 0;   // a wave; one the game itself has stopped
    Kneel(); Later(1100); s_stuck = 1; Frames(); CK(g_rf_sum == sum + 2 && Held() == 2); Sleep(1000); Frames(); CK(!Held() && Is(0) == 665148 && g_rf_sum == sum + 2);   // the queue does not take him: left alone, once for each rest
    s_stuck = 0; Frames(); CK(!Held() && Is(0));
    CK(!g_bs_bad && !g_jo_bad && U32(man[0], 0x11A) == 0);                                                    // no mark of a death
    if (!fails) puts("rest_free_test: ok"); return fails != 0;
}
