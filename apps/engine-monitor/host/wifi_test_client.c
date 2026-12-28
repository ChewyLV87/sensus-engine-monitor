/* SPDX-License-Identifier: GPL-3.0-only */
/* Ordinary, user-initiated IPv4 TCP client using the OS Winsock provider.
 * Fixed path and port. No changes to firewall/permissions, no vehicle bus,
 * no DNS, scanning, forwarding, or recurring connections. */
#include <ihu/ihu.h>
#include "wifi_test_client.h"
#include "live_protocol.h"

#define WSA_WOULD_BLOCK 10035
#define WSA_TIMEOUT 10060
#define INVALID_SOCKET ((unsigned)-1)
#define LIMIT_MS 4000u
#define RESPONSE_LIMIT 1024u
/* 32-bit Windows socket ABI (not POSIX). */
struct ce_addr { unsigned short family; unsigned char port[2], ip[4], zero[8]; };
struct ce_fdset { unsigned count; unsigned sockets[64]; };
struct ce_timeval { int seconds, microseconds; };
struct ws {
    int (*startup)(unsigned short, void *);
    int (*cleanup)(void);
    unsigned (*make_socket)(int, int, int);
    int (*ioctl)(unsigned, int, unsigned *);
    int (*connect)(unsigned, const struct ce_addr *, int);
    int (*select)(int, struct ce_fdset *, struct ce_fdset *, struct ce_fdset *, struct ce_timeval *);
    int (*getsockopt)(unsigned, int, int, char *, int *);
    int (*send)(unsigned, const char *, int, int);
    int (*recv)(unsigned, char *, int, int);
    int (*close)(unsigned);
    int (*error)(void);
};

static int private_ip(const unsigned char *p) {
    return p && (p[0] == 10 || (p[0] == 172 && p[1] >= 16 && p[1] <= 31) || (p[0] == 192 && p[1] == 168));
}
static int remaining(unsigned start) { return (unsigned)((unsigned)GetTickCount() - start) < LIMIT_MS; }
static int timeout(int *detail) { *detail = WSA_TIMEOUT; return -7; }
static int fail(struct ws *w, int *detail, int code) { *detail = w->error(); return code; }

static int connected(struct ws *w, unsigned s, const struct ce_addr *a, unsigned start, int *detail) {
    if (!remaining(start)) return timeout(detail);
    if (w->connect(s,a,sizeof(*a)) == 0) return 1;
    if (w->error() != WSA_WOULD_BLOCK) return fail(w,detail,-6);
    while (remaining(start)) {
        struct ce_fdset wr={1,{s}}, ex={1,{s}};
        struct ce_timeval tv={0,0};
        int ready=w->select(0,0,&wr,&ex,&tv);
        if (ready<0) return fail(w,detail,-6);
        if (ready>0) {
            int error=0, len=sizeof(error);
            if (w->getsockopt(s,0xffff,0x1007,(char*)&error,&len) != 0) return fail(w,detail,-6);
            if (error || len != sizeof(error) || !wr.count || ex.count) { *detail=error; return -6; }
            return 1;
        }
        Sleep(25);
    }
    return timeout(detail);
}

static int str_eq_ci(const char *p, unsigned n, const char *s) {
    unsigned i=0;
    while (s[i]) {
        char c;
        if (i==n) return 0;
        c=p[i]; if (c>='A'&&c<='Z') c=(char)(c-'A'+'a');
        if (c!=s[i]) return 0;
        ++i;
    }
    return i==n;
}
static const char *crlf(const char *p, const char *end) {
    while (end-p>=2) { if (p[0]=='\r'&&p[1]=='\n') return p; ++p; }
    return 0;
}
/* Only accept a bounded HTTP 200 response with a single Content-Length, no
 * transfer encoding and no extra bytes. The message body must be TEST. */
typedef int (*body_parser)(const char *, unsigned, void *);
static int parse_response(const char *buf, unsigned size, body_parser parse, void *out, unsigned max_body) {
    const char *end=buf+size, *p=buf, *line=crlf(p,end);
    unsigned length=0, seen=0;
    if (!line || (!str_eq_ci(p,(unsigned)(line-p),"http/1.0 200 ok") &&
                  !str_eq_ci(p,(unsigned)(line-p),"http/1.1 200 ok"))) return 0;
    p=line+2;
    for (;;) {
        const char *colon,*v;
        line=crlf(p,end); if (!line) return 0;
        if (p==line) { p+=2; break; }
        for (colon=p; colon<line && *colon!=':'; ++colon) {
            char c=*colon; if (!((c>='a'&&c<='z')||(c>='A'&&c<='Z')||(c>='0'&&c<='9')||c=='-')) return 0;
        }
        if (colon==line||colon==p) return 0;
        for (v=colon+1; v<line; ++v) if ((unsigned char)*v<32||(unsigned char)*v>=127) return 0;
        if (str_eq_ci(p,(unsigned)(colon-p),"transfer-encoding")) return 0;
        if (str_eq_ci(p,(unsigned)(colon-p),"content-length")) {
            unsigned digits=0;
            if (seen++) return 0;
            v=colon+1; while (v<line && *v==' ') ++v;
            while (v<line && *v>='0' && *v<='9') {
                if (++digits>3) return 0;
                length=length*10u+(unsigned)(*v-'0'); ++v;
            }
            while (v<line && *v==' ') ++v;
            if (!digits||v!=line||!length||length>max_body) return 0;
        }
        p=line+2;
    }
    return seen==1 && (unsigned)(end-p)==length && parse(p,length,out);
}

static int exchange(struct ws *w, unsigned s, unsigned start, const char *req, unsigned req_len, body_parser parse, void *out, unsigned max_body, int *detail) {
    unsigned sent=0, got=0;
    char response[RESPONSE_LIMIT];
    while (sent<req_len) {
        int n;
        if (!remaining(start)) return timeout(detail);
        n=w->send(s,req+sent,(int)(req_len-sent),0);
        if (n>0 && (unsigned)n<=req_len-sent) sent+=(unsigned)n;
        else if (n==-1 && w->error()==WSA_WOULD_BLOCK) Sleep(25);
        else return fail(w,detail,-8);
    }
    for (;;) {
        int n;
        if (!remaining(start)) return timeout(detail);
        if (got==sizeof(response)) return -9;
        n=w->recv(s,response+got,(int)(sizeof(response)-got),0);
        if (n==0) break;
        if (n>0 && (unsigned)n<=sizeof(response)-got) got+=(unsigned)n;
        else if (n==-1 && w->error()==WSA_WOULD_BLOCK) Sleep(25);
        else return fail(w,detail,-8);
    }
    return parse_response(response,got,parse,out,max_body) ? 1 : -9;
}

static int fetch(const unsigned char ip[4], const char *req, unsigned req_len, body_parser parse, void *out, unsigned max_body, int *detail) {
    struct ws w;
    HANDLE lib;
    int result=-3, started=0;
    unsigned s=INVALID_SOCKET, start=(unsigned)GetTickCount(), nonblocking=1;
    union { unsigned long long align; unsigned char bytes[512]; } wsa;
    struct ce_addr a={2,{0x49,0x4d},{0,0,0,0},{0}}; /* 18765 */
    if (!out || !detail) return -1;
    *detail=0;
    if (!private_ip(ip)) return -1;
    for (unsigned i=0;i<4;i++) a.ip[i]=ip[i];
    lib=LoadLibraryW(L"ws2.dll"); if (!lib) return -2;
    /* The dynamic loader is the same normal API used by the Bluetooth probe. */
#define API(field,name) do { w.field=(__typeof__(w.field))GetProcAddressW(lib,L##name); if (!w.field) goto done; } while(0)
    API(startup,"WSAStartup"); API(cleanup,"WSACleanup"); API(make_socket,"socket");
    API(ioctl,"ioctlsocket"); API(connect,"connect"); API(select,"select");
    API(getsockopt,"getsockopt"); API(send,"send"); API(recv,"recv");
    API(close,"closesocket"); API(error,"WSAGetLastError");
#undef API
    if (!remaining(start)) { result=timeout(detail); goto done; }
    *detail=w.startup(0x0202,wsa.bytes);
    if (*detail) { result=-4; goto done; }
    started=1;
    s=w.make_socket(2,1,6);
    if (s==INVALID_SOCKET) { result=fail(&w,detail,-5); goto done; }
    if (w.ioctl(s,(int)0x8004667e,&nonblocking) != 0) { result=fail(&w,detail,-5); goto done; }
    result=connected(&w,s,&a,start,detail);
    if (result==1) result=exchange(&w,s,start,req,req_len,parse,out,max_body,detail);
done:
    if (s!=INVALID_SOCKET && w.close(s)!=0 && result==1) result=fail(&w,detail,-10);
    if (started && w.cleanup()!=0 && result==1) result=fail(&w,detail,-10);
    if (!FreeLibrary(lib) && result==1) result=-10;
    return result;
}


static int test_body(const char *p,unsigned n,void *out) { return engine_wifi_test_parse(p,n,(struct engine_wifi_test_snapshot*)out); }
int engine_wifi_test_fetch(const unsigned char ip[4], struct engine_wifi_test_snapshot *out, int *detail) {
    static const char req[]="GET /engine-monitor/test HTTP/1.0\r\nConnection: close\r\n\r\n";
    struct engine_wifi_test_snapshot zero={0,0,0,0,0,0};
    int result;
    if(!out||!detail)return -1;
    *out=zero;
    result=fetch(ip,req,sizeof(req)-1,test_body,out,160,detail);
    if(result!=1)*out=zero;
    return result;
}
struct live_context { const char *key,*nonce; struct engine_live_snapshot *out; };
static int live_body(const char *p,unsigned n,void *raw) {
    struct live_context *c=raw;
    return engine_live_parse(p,n,c->key,c->nonce,c->out);
}
static unsigned append(char *dst,unsigned n,const char *src,unsigned len) {
    for(unsigned i=0;i<len;i++)dst[n++]=src[i];
    return n;
}
int engine_live_fetch(const unsigned char ip[4],const char *key,struct engine_live_snapshot *out,int *detail) {
    static const char hex[]="0123456789abcdef", prefix[]="GET /engine-monitor/live?nonce=", suffix[]=" HTTP/1.0\r\nConnection: close\r\n\r\n";
    char nonce[EM_NONCE_LEN],auth[64],signed_req[37],req[256];
    unsigned char rnd[16];unsigned n=0;
    struct engine_live_snapshot zero={{0},0};
    struct live_context c={key,nonce,out};
    HANDLE dll;
    int (*random_bytes)(unsigned,unsigned char*);
    int result;
    if(!out||!detail)return -1;
    *out=zero;*detail=0;
    if(!private_ip(ip)||!engine_live_key_valid(key))return -1;
    /* Use the documented OS random provider; never downgrade to a predictable nonce. */
    dll=LoadLibraryW(L"coredll.dll");if(!dll)return -11;
    random_bytes=(__typeof__(random_bytes))GetProcAddressW(dll,L"CeGenRandom");
    result=random_bytes && random_bytes(sizeof(rnd),rnd);
    if(!FreeLibrary(dll)||!result)return -11;
    for(unsigned i=0;i<16;i++){nonce[2*i]=hex[rnd[i]>>4];nonce[2*i+1]=hex[rnd[i]&15];}
    append(signed_req,0,"GET\n",4);append(signed_req,4,nonce,32);signed_req[36]='\n';
    engine_live_mac(key,signed_req,sizeof(signed_req),auth);
    n=append(req,n,prefix,sizeof(prefix)-1);n=append(req,n,nonce,32);
    n=append(req,n,"&mac=",5);n=append(req,n,auth,64);n=append(req,n,suffix,sizeof(suffix)-1);
    result=fetch(ip,req,n,live_body,&c,512,detail);
    if(result!=1)*out=zero;
    return result;
}
