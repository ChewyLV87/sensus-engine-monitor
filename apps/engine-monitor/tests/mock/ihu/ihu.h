/* SPDX-License-Identifier: GPL-3.0-only */
/* Only the OS symbols used by wifi_test_client.c; host test, not the SDK. */
#include <stddef.h>
typedef void *HANDLE;
HANDLE LoadLibraryW(const wchar_t *);
void *GetProcAddressW(HANDLE, const wchar_t *);
int FreeLibrary(HANDLE);
unsigned GetTickCount(void);
void Sleep(unsigned);
