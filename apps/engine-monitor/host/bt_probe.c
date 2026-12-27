/* SPDX-License-Identifier: GPL-3.0-only */
/* Check availability of the OS's normal Bluetooth RFCOMM socket provider.
 * No device discovery, pairing, connection, sends, or vehicle requests. */
#include <ihu/ihu.h>

typedef int (*startup_fn)(unsigned short, void *);
typedef int (*cleanup_fn)(void);
typedef unsigned (*socket_fn)(int, int, int);
typedef int (*close_fn)(unsigned);
typedef int (*error_fn)(void);

/* Results: 1 = socket available (NOT connected), -1 = no library,
 * -2 = missing API, -3 = initialization failed, -4 = socket rejected,
 * -5 = cleanup failed. detail is a Winsock status where available. */
int engine_bt_probe(int *detail) {
    *detail = 0;
    HANDLE dll = LoadLibraryW(L"ws2.dll");
    if (!dll) return -1;
    startup_fn startup = (startup_fn)GetProcAddressW(dll, L"WSAStartup");
    cleanup_fn cleanup = (cleanup_fn)GetProcAddressW(dll, L"WSACleanup");
    socket_fn make_socket = (socket_fn)GetProcAddressW(dll, L"socket");
    close_fn close_socket = (close_fn)GetProcAddressW(dll, L"closesocket");
    error_fn last_error = (error_fn)GetProcAddressW(dll, L"WSAGetLastError");
    int result = -2;
    if (startup && cleanup && make_socket && close_socket && last_error) {
        /* Winsock 2 WSADATA on 32-bit Windows fits in this aligned buffer. */
        union { unsigned long long alignment; unsigned char bytes[512]; } wsa;
        int rc = startup(0x0202, wsa.bytes);
        if (rc != 0) {
            *detail = rc;
            result = -3;
        } else {
            /* AF_BTH = 32, SOCK_STREAM = 1, BTHPROTO_RFCOMM = 3. */
            unsigned s = make_socket(32, 1, 3);
            if (s == (unsigned)-1) {
                *detail = last_error();
                result = -4;
            } else if (close_socket(s) != 0) {
                *detail = last_error();
                result = -5;
            } else {
                result = 1;
            }
            if (cleanup() != 0 && result == 1) {
                *detail = last_error();
                result = -5;
            }
        }
    }
    FreeLibrary(dll);
    return result;
}
