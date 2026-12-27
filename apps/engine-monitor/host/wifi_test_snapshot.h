/* SPDX-License-Identifier: GPL-3.0-only */
#ifndef ENGINE_WIFI_TEST_SNAPSHOT_H
#define ENGINE_WIFI_TEST_SNAPSHOT_H
/* Strict parser for synthetic link-test snapshots, not vehicle telemetry.
 * Fields use fixed units; present bits mark available readings. */
struct engine_wifi_test_snapshot {
    int coolant_c10, oil_c10, gearbox_c10, battery_mv, boost_abs_mbar;
    unsigned present;
};
enum {
    ENGINE_TEST_COOLANT=1, ENGINE_TEST_OIL=2, ENGINE_TEST_GEARBOX=4,
    ENGINE_TEST_BATTERY=8, ENGINE_TEST_BOOST_ABS=16
};
/* Parse an exact EMLINK/1 TEST body of <= 160 bytes. Failure clears output. */
int engine_wifi_test_parse(const char *body, unsigned len,
                           struct engine_wifi_test_snapshot *out);
#endif
