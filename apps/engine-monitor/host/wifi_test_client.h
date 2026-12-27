/* SPDX-License-Identifier: GPL-3.0-only */
#ifndef ENGINE_WIFI_TEST_CLIENT_H
#define ENGINE_WIFI_TEST_CLIENT_H
#include "wifi_test_snapshot.h"
/* One unauthenticated synthetic link test, not a telemetry transport.
 * ip is an explicitly selected RFC1918 IPv4 address (four network-order bytes).
 * Returns 1 on success. On failure, returns one negative status and clears out.
 * Detail is a Winsock error when applicable. Call off the GUI thread. */
int engine_wifi_test_fetch(const unsigned char ip[4], struct engine_wifi_test_snapshot *out, int *detail);
#endif
