#include <stddef.h>
typedef void *HANDLE;
HANDLE LoadLibraryW(const wchar_t *);
void *GetProcAddressW(HANDLE, const wchar_t *);
int FreeLibrary(HANDLE);
