/* SPDX-License-Identifier: GPL-3.0-only */
#include "wifi_test_snapshot.h"

static int literal(const char **p, const char *end, const char *s) {
    while (*s) {
        if (*p == end || **p != *s) return 0;
        ++*p; ++s;
    }
    return 1;
}
static int number(const char **p, const char *end, int *out, int lo, int hi, unsigned *present, unsigned bit) {
    int sign=1, val=0, digits=0;
    if (*p == end) return 0;
    if (**p == 'N') return literal(p,end,"NA\n");
    if (**p == '-') { sign=-1; ++*p; }
    while (*p != end && **p >= '0' && **p <= '9') {
        if (++digits > 5) return 0;
        val = val*10 + (**p-'0'); ++*p;
    }
    val *= sign;
    if (!digits || val < lo || val > hi || !literal(p,end,"\n")) return 0;
    *out=val; *present |= bit; return 1;
}
int engine_wifi_test_parse(const char *body, unsigned len, struct engine_wifi_test_snapshot *out) {
    struct engine_wifi_test_snapshot tmp={0,0,0,0,0,0};
    const char *p, *end;
    if (!out) return 0;
    *out=tmp;
    if (!body || !len || len > 160) return 0;
    p=body; end=body+len;
    if (!literal(&p,end,"EMLINK/1 TEST\n") ||
        !literal(&p,end,"coolant_c10=") || !number(&p,end,&tmp.coolant_c10,-400,2000,&tmp.present,ENGINE_TEST_COOLANT) ||
        !literal(&p,end,"oil_c10=") || !number(&p,end,&tmp.oil_c10,-400,2000,&tmp.present,ENGINE_TEST_OIL) ||
        !literal(&p,end,"gearbox_c10=") || !number(&p,end,&tmp.gearbox_c10,-400,2000,&tmp.present,ENGINE_TEST_GEARBOX) ||
        !literal(&p,end,"battery_mv=") || !number(&p,end,&tmp.battery_mv,0,20000,&tmp.present,ENGINE_TEST_BATTERY) ||
        !literal(&p,end,"boost_abs_mbar=") || !number(&p,end,&tmp.boost_abs_mbar,0,6000,&tmp.present,ENGINE_TEST_BOOST_ABS) ||
        p != end) return 0;
    *out=tmp; return 1;
}
