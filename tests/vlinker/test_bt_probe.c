#include <assert.h>
#include <stdio.h>
#include <wchar.h>
#include "ihu/ihu.h"
int engine_bt_probe(int *);
static int mode, starts, cleans, socks, closes, frees;
static int stub_start(unsigned short v, void *b) {
    assert(v == 0x0202 && b != NULL); starts++; return mode == 3 ? 10092 : 0;
}
static int stub_cleanup(void) { cleans++; return mode == 6 ? -1 : 0; }
static unsigned stub_socket(int family, int type, int protocol) {
    assert(family == 32 && type == 1 && protocol == 3);
    socks++; return mode == 4 ? (unsigned)-1 : 7;
}
static int stub_close(unsigned s) { assert(s == 7); closes++; return mode == 5 ? -1 : 0; }
static int stub_error(void) { return 10047; }
HANDLE LoadLibraryW(const wchar_t *name) {
    assert(wcscmp(name, L"ws2.dll") == 0);
    return mode == 1 ? NULL : (HANDLE)1;
}
void *GetProcAddressW(HANDLE h, const wchar_t *name) {
    assert(h != NULL);
    if (!wcscmp(name, L"WSAStartup")) return stub_start;
    if (!wcscmp(name, L"WSACleanup")) return stub_cleanup;
    if (!wcscmp(name, L"socket")) return mode == 2 ? NULL : stub_socket;
    if (!wcscmp(name, L"closesocket")) return stub_close;
    if (!wcscmp(name, L"WSAGetLastError")) return stub_error;
    assert(0);
    return NULL;
}
int FreeLibrary(HANDLE h) { assert(h != NULL); frees++; return 1; }
int main(void) {
    const int expected[] = {1, -1, -2, -3, -4, -5, -5};
    for (mode=0; mode<7; mode++) {
        int detail=99;
        starts=cleans=socks=closes=frees=0;
        assert(engine_bt_probe(&detail)==expected[mode]);
        assert(starts==(mode==0||mode>=3));
        assert(socks==(mode==0||mode>=4));
        assert(cleans==socks);
        assert(closes==(mode==0||mode>=5));
        assert(frees==(mode!=1));
        assert(detail==(mode==3 ? 10092 : mode>=4 ? 10047 : 0));
    }
    puts("PASS: probe mock tests 7/7");
}
