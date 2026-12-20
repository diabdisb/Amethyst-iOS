#include <assert.h>
#include <stdbool.h>
#include <stdint.h>
typedef struct {
    uint64_t windowStart, previousEnd, worstGap, worstOutside, worstBridge, worstEGL;
    uint32_t bins[6], samples;
} AmeFramePacing;
static bool ame_pace_record(AmeFramePacing *p, uint64_t entry, uint64_t eglStart,
                            uint64_t end, bool ok) {
    uint64_t previous = p->previousEnd;
    p->previousEnd = ok ? end : 0;
    if (!ok || !previous || entry < previous || eglStart < entry || end < eglStart)
        return false;
    uint64_t gap = end - previous;
    if (!p->windowStart) p->windowStart = previous;
    // 120/60/30 Hz pacing bands with modest clock/scheduler tolerance.
    unsigned bin = gap <= 10000 ? 0 : gap <= 18000 ? 1 : gap <= 34000 ? 2 :
                   gap <= 50000 ? 3 : gap <= 100000 ? 4 : 5;
    p->bins[bin]++;
    p->samples++;
    if (gap > p->worstGap) {
        p->worstGap = gap;
        p->worstOutside = entry - previous; // game, rendering translation, pacing, scheduling
        p->worstBridge = eglStart - entry;  // launcher geometry/forensics work
        p->worstEGL = end - eglStart;        // EGL call, may include waits; not GPU time
    }
    return end - p->windowStart >= 5000000;
}


int main(void) {
    AmeFramePacing p={0};
    uint64_t end=10000;
    assert(!ame_pace_record(&p, 8000, 9500, end, true));
    for (unsigned i=0;i<593;i++) {
        assert(!ame_pace_record(&p, end+7000, end+7500, end+8333, true));
        end+=8333;
    }
    assert(ame_pace_record(&p,end+57000,end+58000,end+59000,true));
    assert(p.samples==594 && p.bins[0]==593 && p.bins[4]==1);
    assert(p.worstGap==59000 && p.worstOutside==57000 && p.worstBridge==1000 && p.worstEGL==1000);
    assert(!ame_pace_record(&p,end+60000,end+61000,end+62000,false));
    assert(!ame_pace_record(&p,end+63000,end+64000,end+65000,true));
    assert(p.samples==594);
}
