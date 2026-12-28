/* SPDX-License-Identifier: GPL-3.0-only */
/* SHA-256 per FIPS 180-4; HMAC per RFC 2104. Fixed-size private link protocol. */
#include "live_protocol.h"
#include <stdint.h>
struct sha { uint32_t h[8], length; unsigned n; unsigned char b[64]; };
static const uint32_t k[64]={
0x428a2f98,0x71374491,0xb5c0fbcf,0xe9b5dba5,0x3956c25b,0x59f111f1,0x923f82a4,0xab1c5ed5,
0xd807aa98,0x12835b01,0x243185be,0x550c7dc3,0x72be5d74,0x80deb1fe,0x9bdc06a7,0xc19bf174,
0xe49b69c1,0xefbe4786,0x0fc19dc6,0x240ca1cc,0x2de92c6f,0x4a7484aa,0x5cb0a9dc,0x76f988da,
0x983e5152,0xa831c66d,0xb00327c8,0xbf597fc7,0xc6e00bf3,0xd5a79147,0x06ca6351,0x14292967,
0x27b70a85,0x2e1b2138,0x4d2c6dfc,0x53380d13,0x650a7354,0x766a0abb,0x81c2c92e,0x92722c85,
0xa2bfe8a1,0xa81a664b,0xc24b8b70,0xc76c51a3,0xd192e819,0xd6990624,0xf40e3585,0x106aa070,
0x19a4c116,0x1e376c08,0x2748774c,0x34b0bcb5,0x391c0cb3,0x4ed8aa4a,0x5b9cca4f,0x682e6ff3,
0x748f82ee,0x78a5636f,0x84c87814,0x8cc70208,0x90befffa,0xa4506ceb,0xbef9a3f7,0xc67178f2};
static uint32_t rr(uint32_t x,unsigned n){return (x>>n)|(x<<(32-n));}
static void block(struct sha *s){
    uint32_t w[64],a,b,c,d,e,f,g,h;
    for(unsigned i=0;i<16;i++)w[i]=((uint32_t)s->b[4*i]<<24)|((uint32_t)s->b[4*i+1]<<16)|((uint32_t)s->b[4*i+2]<<8)|s->b[4*i+3];
    for(unsigned i=16;i<64;i++){uint32_t x=w[i-15],y=w[i-2];w[i]=w[i-16]+(rr(x,7)^rr(x,18)^(x>>3))+w[i-7]+(rr(y,17)^rr(y,19)^(y>>10));}
    a=s->h[0];b=s->h[1];c=s->h[2];d=s->h[3];e=s->h[4];f=s->h[5];g=s->h[6];h=s->h[7];
    for(unsigned i=0;i<64;i++){uint32_t t=h+(rr(e,6)^rr(e,11)^rr(e,25))+((e&f)^(~e&g))+k[i]+w[i],u=(rr(a,2)^rr(a,13)^rr(a,22))+((a&b)^(a&c)^(b&c));h=g;g=f;f=e;e=d+t;d=c;c=b;b=a;a=t+u;}
    s->h[0]+=a;s->h[1]+=b;s->h[2]+=c;s->h[3]+=d;s->h[4]+=e;s->h[5]+=f;s->h[6]+=g;s->h[7]+=h;
}
static void init(struct sha *s){static const uint32_t start[8]={0x6a09e667,0xbb67ae85,0x3c6ef372,0xa54ff53a,0x510e527f,0x9b05688c,0x1f83d9ab,0x5be0cd19};for(unsigned i=0;i<8;i++)s->h[i]=start[i];s->length=0;s->n=0;}
static void add(struct sha *s,const unsigned char *p,unsigned n){s->length+=n;while(n--){s->b[s->n++]=*p++;if(s->n==64){block(s);s->n=0;}}}
static void final(struct sha *s,unsigned char *out){
    uint32_t bits=s->length*8;unsigned char byte=0x80,zero=0,len[8]={0,0,0,0,0,0,0,0};
    add(s,&byte,1);while(s->n!=56)add(s,&zero,1);
    for(unsigned i=0;i<4;i++)len[7-i]=(unsigned char)(bits>>(8*i));
    add(s,len,8);
    for(unsigned i=0;i<32;i++)out[i]=(unsigned char)(s->h[i/4]>>(24-8*(i%4)));
}
int engine_live_key_valid(const char *key){if(!key)return 0;for(unsigned i=0;i<EM_KEY_LEN;i++)if(key[i]<'0'||key[i]>'9')return 0;return key[EM_KEY_LEN]==0;}
void engine_live_mac(const char *key,const char *data,unsigned len,char hex[64]){
    struct sha s;unsigned char inner[32],pad[64];static const char digits[]="0123456789abcdef";
    for(unsigned i=0;i<64;i++)pad[i]=(unsigned char)((i<EM_KEY_LEN?key[i]:0)^0x36);
    init(&s);add(&s,pad,64);add(&s,(const unsigned char*)data,len);final(&s,inner);
    for(unsigned i=0;i<64;i++)pad[i]=(unsigned char)((i<EM_KEY_LEN?key[i]:0)^0x5c);
    init(&s);add(&s,pad,64);add(&s,inner,32);final(&s,inner);
    for(unsigned i=0;i<32;i++){hex[i*2]=digits[inner[i]>>4];hex[i*2+1]=digits[inner[i]&15];}
}
static int same(const char *a,const char *b,unsigned n){unsigned diff=0;for(unsigned i=0;i<n;i++)diff|=(unsigned char)a[i]^(unsigned char)b[i];return diff==0;}
static int literal(const char **p,const char *end,const char *s){while(*s){if(*p==end||**p!=*s)return 0;++*p;++s;}return 1;}
static int number(const char **p,const char *end,int *value,int lo,int hi,unsigned *present,unsigned bit){
    int sign=1,n=0,digits=0;
    if(*p==end)return 0;
    if(**p=='N')return literal(p,end,"NA\n");
    if(**p=='-'){sign=-1;++*p;}
    while(*p!=end&&**p>='0'&&**p<='9'){if(++digits>7)return 0;n=10*n+(**p-'0');++*p;}
    n*=sign;
    if(!digits||n<lo||n>hi||!literal(p,end,"\n"))return 0;
    *value=n;*present|=bit;return 1;
}
int engine_live_parse(const char *body,unsigned len,const char *key,const char *nonce,struct engine_live_snapshot *out){
    static const char *fields[EM_METRICS]={"boost=","power=","torque=","coolant=","oil=","gforce=","soot=","fuel=","oillevel=","adblue=","supply="};
    static const int lo[EM_METRICS]={-1000,0,-2000000,-40000,-40000,-20000,0,0,0,0,0},hi[EM_METRICS]={5000,1500000,2000000,200000,200000,20000,1000000,200000,100000,100000,20000};
    struct engine_live_snapshot tmp={{0},0};const char *p,*end;char mac[64];
    if(!out)return 0;
    *out=tmp;
    if(!body||len<100||len>512||!nonce||!engine_live_key_valid(key))return 0;
    end=body+len-69; /* "mac=" + 64 hex + newline */
    p=end;if(!literal(&p,body+len,"mac=")||p[64]!='\n')return 0;
    engine_live_mac(key,body,(unsigned)(end-body),mac);
    if(!same(p,mac,64))return 0;
    p=body;
    if(!literal(&p,end,"EMLINK/2 LIVE\nnonce=")||end-p<EM_NONCE_LEN||!same(p,nonce,EM_NONCE_LEN))return 0;
    p+=EM_NONCE_LEN;if(!literal(&p,end,"\n"))return 0;
    for(unsigned i=0;i<EM_METRICS;i++)if(!literal(&p,end,fields[i])||!number(&p,end,&tmp.milli[i],lo[i],hi[i],&tmp.present,1u<<i))return 0;
    if(p!=end)return 0;
    *out=tmp;return 1;
}
