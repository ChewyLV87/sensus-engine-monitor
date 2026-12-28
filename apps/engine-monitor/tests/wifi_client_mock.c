/* SPDX-License-Identifier: GPL-3.0-only */
#include <assert.h>
#include <stdio.h>
#include <string.h>
#include <wchar.h>
#include "ihu/ihu.h"
#include "wifi_test_client.h"
#include "live_protocol.h"

struct ce_addr { unsigned short family; unsigned char port[2], ip[4], zero[8]; };
struct ce_fdset { unsigned count; unsigned sockets[64]; };
struct ce_timeval { int seconds,microseconds; };
static const char body[]="EMLINK/1 TEST\ncoolant_c10=720\noil_c10=615\ngearbox_c10=540\nbattery_mv=12400\nboost_abs_mbar=1030\n";
static const char test_request[]="GET /engine-monitor/test HTTP/1.0\r\nConnection: close\r\n\r\n";
static char live_request[256];
static const char *request=test_request;
static unsigned request_len;
static int rng_missing;
static unsigned time_ms, loads, frees, starts, cleans, socks, closes, connect_calls, sends, recvs, sent, offset, response_len;
static int mode, error;
static char response[900];
static unsigned char expected_ip[4]={172,20,10,1};

enum { OK, NO_LIBRARY, NO_API, STARTUP, SOCKET_FAIL, IOCTL_FAIL, DENIED, CONNECT_TIMEOUT,
       CONNECT_REFUSED, SEND_TIMEOUT, RECV_TIMEOUT, BAD_BODY, WRONG_LENGTH, DOUBLE_LENGTH,
       TRANSFER_ENCODING, SHORT_RESPONSE, EXTRA_BODY, OVERSIZE, CLOSE_FAIL, CLEANUP_FAIL,
       INVALID_IP, MISSING_VALUE, IMMEDIATE_CONNECT, SELECT_FAIL, SOCKET_OPTION_FAIL, SEND_FAIL, RECV_FAIL,
       BAD_STATUS, FREE_FAIL, CLOCK_WRAP };
static int stub_start(unsigned short v, void *b) { assert(v==0x0202 && b); starts++; return mode==STARTUP?10092:0; }
static int stub_cleanup(void) { cleans++; error=10022; return mode==CLEANUP_FAIL?-1:0; }
static unsigned stub_socket(int family,int type,int protocol) { assert(family==2 && type==1 && protocol==6); socks++; error=10047; return mode==SOCKET_FAIL?(unsigned)-1:7; }
static int stub_ioctl(unsigned s,int cmd,unsigned *arg) { assert(s==7 && (unsigned)cmd==0x8004667e && *arg==1); error=10022;return mode==IOCTL_FAIL?-1:0; }
static int stub_connect(unsigned s,const struct ce_addr *a,int len) {
    assert(s==7&&len==16&&a->family==2&&a->port[0]==0x49&&a->port[1]==0x4d);
    assert(memcmp(a->ip,expected_ip,4)==0);
    connect_calls++; if(mode==IMMEDIATE_CONNECT)return 0; error=mode==DENIED?10013:10035;return -1;
}
static int stub_select(int n,struct ce_fdset *rd,struct ce_fdset *wr,struct ce_fdset *ex,struct ce_timeval *tv) {
    assert(n==0&&!rd&&wr->count==1&&wr->sockets[0]==7&&ex->count==1&&ex->sockets[0]==7&&tv->seconds==0&&tv->microseconds==0);
    if(mode==SELECT_FAIL){error=10022;return -1;}
    if(mode==CONNECT_TIMEOUT){wr->count=ex->count=0;return 0;}
    if(mode==CONNECT_REFUSED)wr->count=0;else ex->count=0;
    return 1;
}
static int stub_getsockopt(unsigned s,int level,int name,char *val,int *len) {
    assert(s==7&&level==0xffff&&name==0x1007&&*len==4);
    if(mode==SOCKET_OPTION_FAIL){error=10022;return -1;}
    int v=mode==CONNECT_REFUSED?10061:0; memcpy(val,&v,4);return 0;
}
static int stub_send(unsigned s,const char *p,int n,int flags) {
    assert(s==7&&flags==0&&n>0); sends++;
    if(mode==SEND_FAIL){error=10054;return -1;}
    if(mode==SEND_TIMEOUT || sends==1){error=10035;return -1;}
    if(n>11)n=11;
    assert(sent+(unsigned)n<=request_len&&memcmp(p,request+sent,(unsigned)n)==0); sent+=(unsigned)n;return n;
}
static int stub_recv(unsigned s,char *p,int n,int flags) {
    assert(s==7&&flags==0&&n>0&&sent==request_len);recvs++;
    if(mode==RECV_FAIL){error=10054;return -1;}
    if(mode==RECV_TIMEOUT||recvs==1){error=10035;return -1;}
    if(offset==response_len)return 0;
    if(n>17)n=17;
    if((unsigned)n>response_len-offset)n=(int)(response_len-offset);
    memcpy(p,response+offset,(unsigned)n);offset+=(unsigned)n;return n;
}
static int stub_close(unsigned s){assert(s==7);closes++;error=10022;return mode==CLOSE_FAIL?-1:0;}
static int stub_error(void){return error;}
static int stub_random(unsigned n,unsigned char *p){assert(n==16);for(unsigned i=0;i<n;i++)p[i]=(unsigned char)i;return 1;}
HANDLE LoadLibraryW(const wchar_t *name){
    if(!wcscmp(name,L"coredll.dll"))return (HANDLE)2;
    assert(wcscmp(name,L"ws2.dll")==0);loads++;return mode==NO_LIBRARY?NULL:(HANDLE)1;
}
void *GetProcAddressW(HANDLE h,const wchar_t *name){if(h==(HANDLE)2){assert(!wcscmp(name,L"CeGenRandom"));return rng_missing?NULL:stub_random;}assert(h==(HANDLE)1);
    if(mode==NO_API && !wcscmp(name,L"recv"))return NULL;
#define MAP(n,f) if(!wcscmp(name,L##n))return f
    MAP("WSAStartup",stub_start); MAP("WSACleanup",stub_cleanup); MAP("socket",stub_socket);
    MAP("ioctlsocket",stub_ioctl); MAP("connect",stub_connect); MAP("select",stub_select);
    MAP("getsockopt",stub_getsockopt); MAP("send",stub_send); MAP("recv",stub_recv);
    MAP("closesocket",stub_close); MAP("WSAGetLastError",stub_error);
#undef MAP
    assert(0);return NULL;
}
int FreeLibrary(HANDLE h){if(h==(HANDLE)2)return 1;assert(h==(HANDLE)1);frees++;return mode!=FREE_FAIL;}
unsigned GetTickCount(void){return time_ms;}
void Sleep(unsigned ms){assert(ms==25);time_ms+=ms;}
static void reset(int scenario) {
    request=test_request;request_len=sizeof(test_request)-1;rng_missing=0;
    mode=scenario; error=0;time_ms=loads=frees=starts=cleans=socks=closes=connect_calls=sends=recvs=sent=offset=0;
    if (mode==CLOCK_WRAP) time_ms=(unsigned)-15;
    char payload[200]; strcpy(payload,body);
    if(mode==BAD_BODY)memcpy(payload+9,"LIVE",4);
    if(mode==MISSING_VALUE){char *p=strstr(payload,"615");memmove(p+2,p+3,strlen(p+3)+1);memcpy(p,"NA",2);}
    unsigned n=(unsigned)strlen(payload);
    const char *additional=mode==DOUBLE_LENGTH?"Content-Length: 1\r\n":mode==TRANSFER_ENCODING?"Transfer-Encoding: chunked\r\n":"";
    int r=snprintf(response,sizeof response,"HTTP/1.0 %s\r\nContent-Type: text/plain\r\n%sContent-Length: %u\r\nConnection: close\r\n\r\n%s",mode==BAD_STATUS?"404 Not Found":"200 OK",additional,n+(mode==WRONG_LENGTH?1:0),payload);
    assert(r>0&&(unsigned)r<sizeof response);response_len=(unsigned)r;
    if(mode==SHORT_RESPONSE)response_len--;
    if(mode==EXTRA_BODY)response[response_len++]='X';
    if(mode==OVERSIZE){memset(response,'X',sizeof response);response_len=sizeof response;}
}
int main(void){
    const struct {int mode,result,detail;} cases[]={
        {OK,1,0},{NO_LIBRARY,-2,0},{NO_API,-3,0},{STARTUP,-4,10092},
        {SOCKET_FAIL,-5,10047},{IOCTL_FAIL,-5,10022},{DENIED,-6,10013},
        {CONNECT_TIMEOUT,-7,10060},{CONNECT_REFUSED,-6,10061},{SEND_TIMEOUT,-7,10060},
        {RECV_TIMEOUT,-7,10060},{BAD_BODY,-9,0},{WRONG_LENGTH,-9,0},{DOUBLE_LENGTH,-9,0},
        {TRANSFER_ENCODING,-9,0},{SHORT_RESPONSE,-9,0},{EXTRA_BODY,-9,0},{OVERSIZE,-9,0},
        {CLOSE_FAIL,-10,10022},{CLEANUP_FAIL,-10,10022},{INVALID_IP,-1,0},
        {MISSING_VALUE,1,0},{IMMEDIATE_CONNECT,1,0},{SELECT_FAIL,-6,10022},
        {SOCKET_OPTION_FAIL,-6,10022},{SEND_FAIL,-8,10054},{RECV_FAIL,-8,10054},
        {BAD_STATUS,-9,0},{FREE_FAIL,-10,0},{CLOCK_WRAP,1,0}};
    for (unsigned i=0;i<sizeof cases/sizeof cases[0];i++){
        struct engine_wifi_test_snapshot sample={1,2,3,4,5,31};int detail=-99;
        unsigned char invalid[4]={8,8,8,8}; reset(cases[i].mode);
        int result=engine_wifi_test_fetch(mode==INVALID_IP?invalid:expected_ip,&sample,&detail);
        if(result!=cases[i].result||detail!=cases[i].detail){fprintf(stderr,"case %u: got %d,%d expected %d,%d\n",i,result,detail,cases[i].result,cases[i].detail);return 1;}
        if(mode==INVALID_IP)assert(loads==0);else assert(loads==1);
        assert(frees==(loads&&mode!=NO_LIBRARY)); assert(cleans==(starts&&mode!=STARTUP));
        assert(closes==(socks&&mode!=SOCKET_FAIL));assert(connect_calls<=1);
        if(result==1) {
            assert(sample.coolant_c10==720&&sample.gearbox_c10==540&&sample.battery_mv==12400&&sample.boost_abs_mbar==1030);
            assert(sample.present==(mode==MISSING_VALUE?29u:31u));
            assert(sample.oil_c10==(mode==MISSING_VALUE?0:615));
        } else assert(sample.present==0&&sample.coolant_c10==0&&sample.oil_c10==0&&sample.gearbox_c10==0&&sample.battery_mv==0&&sample.boost_abs_mbar==0);
    }
    printf("PASS: native Wi-Fi receiver mock cases %zu/%zu\n",sizeof cases/sizeof cases[0],sizeof cases/sizeof cases[0]);
    /* Read-only live request with a deterministic mock OS random nonce.
       The C MAC itself is independently checked against Python hmac. */
    const char key[]="123456789012345678901234",nonce[]="000102030405060708090a0b0c0d0e0f";
    const char payload[]="EMLINK/2 LIVE\nnonce=000102030405060708090a0b0c0d0e0f\nboost=1420\npower=186000\ntorque=412000\ncoolant=92000\noil=98000\ngforce=NA\nsoot=NA\nfuel=7400\noillevel=NA\nadblue=NA\nsupply=12500\n";
    for(unsigned i=0;i<5;i++){
        struct engine_live_snapshot snap={{1},0xffffffff};int detail=-99;char mac[65],signed_req[38],packet[512];
        reset(OK);if(i==2)rng_missing=1;
        snprintf(signed_req,sizeof signed_req,"GET\n%s\n",nonce);
        engine_live_mac(key,signed_req,37,mac);mac[64]=0;
        request_len=(unsigned)snprintf(live_request,sizeof live_request,"GET /engine-monitor/live?nonce=%s&mac=%s HTTP/1.0\r\nConnection: close\r\n\r\n",nonce,mac);request=live_request;
        engine_live_mac(key,payload,sizeof(payload)-1,mac);mac[64]=0;if(i==1)mac[0]=mac[0]=='0'?'1':'0';
        unsigned len=(unsigned)snprintf(packet,sizeof packet,"%smac=%s\n",payload,mac);
        response_len=(unsigned)snprintf(response,sizeof response,"HTTP/1.0 200 OK\r\nContent-Length: %u\r\nConnection: close\r\n\r\n%s",len,packet);
        if(i==3)mode=DENIED;
        int got=engine_live_fetch(expected_ip,i==4?"short":key,&snap,&detail);
        if(i==0){assert(got==1&&snap.milli[0]==1420&&snap.milli[3]==92000&&snap.present==1183);}
        else {assert(got==(i==1?-9:i==2?-11:i==3?-6:-1));assert(snap.present==0);}
    }
    puts("PASS: native authenticated live fetch cases 5/5");
    return 0;
}

