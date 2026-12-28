/* SPDX-License-Identifier: GPL-3.0-only */
#ifndef ENGINE_LIVE_PROTOCOL_H
#define ENGINE_LIVE_PROTOCOL_H
#define EM_KEY_LEN 24
#define EM_NONCE_LEN 32
#define EM_METRICS 11
struct engine_live_snapshot { int milli[EM_METRICS]; unsigned present; };
/* No credentials or measurements are logged or stored. */
int engine_live_key_valid(const char *key);
void engine_live_mac(const char *key, const char *data, unsigned len, char hex[64]);
int engine_live_parse(const char *body, unsigned len, const char *key,
                      const char *nonce, struct engine_live_snapshot *out);
int engine_live_fetch(const unsigned char ip[4], const char *key,
                      struct engine_live_snapshot *out, int *detail);
#endif
