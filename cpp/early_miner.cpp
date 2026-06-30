// ===========================================================================
// early_miner.cpp -- portable reconstruction of an early-Bitcoin distributed
// CPU miner.  N worker threads, each owning a nonce byte-residue lane:
//   worker L searches { L, L+256, L+512, ... }  -> low byte of nonce = worker id.
// With N <= 64 workers, winning nonces have low byte in [0,63], so header-nonce
// bits 6 and 7 are always 0 (the early-chain fingerprint).
//
// Build:  g++ -O2 -std=c++17 -pthread early_miner.cpp -o early_miner
// Run:    ./early_miner [n_workers] [n_blocks]      (defaults: 64 1000)
//
// Educational/historical reconstruction. No identity attribution.
// ===========================================================================
#include <cstdint>
#include <cstring>
#include <cstdio>
#include <cstdlib>
#include <vector>
#include <thread>

static const uint32_t K[64] = {
0x428a2f98,0x71374491,0xb5c0fbcf,0xe9b5dba5,0x3956c25b,0x59f111f1,0x923f82a4,0xab1c5ed5,
0xd807aa98,0x12835b01,0x243185be,0x550c7dc3,0x72be5d74,0x80deb1fe,0x9bdc06a7,0xc19bf174,
0xe49b69c1,0xefbe4786,0x0fc19dc6,0x240ca1cc,0x2de92c6f,0x4a7484aa,0x5cb0a9dc,0x76f988da,
0x983e5152,0xa831c66d,0xb00327c8,0xbf597fc7,0xc6e00bf3,0xd5a79147,0x06ca6351,0x14292967,
0x27b70a85,0x2e1b2138,0x4d2c6dfc,0x53380d13,0x650a7354,0x766a0abb,0x81c2c92e,0x92722c85,
0xa2bfe8a1,0xa81a664b,0xc24b8b70,0xc76c51a3,0xd192e819,0xd6990624,0xf40e3585,0x106aa070,
0x19a4c116,0x1e376c08,0x2748774c,0x34b0bcb5,0x391c0cb3,0x4ed8aa4a,0x5b9cca4f,0x682e6ff3,
0x748f82ee,0x78a5636f,0x84c87814,0x8cc70208,0x90befffa,0xa4506ceb,0xbef9a3f7,0xc67178f2};
static inline uint32_t ror(uint32_t x,int n){return (x>>n)|(x<<(32-n));}

static void sha256(const uint8_t* msg,size_t len,uint8_t out[32]){
    uint32_t h[8]={0x6a09e667,0xbb67ae85,0x3c6ef372,0xa54ff53a,0x510e527f,0x9b05688c,0x1f83d9ab,0x5be0cd19};
    size_t total=((len+8)/64+1)*64; std::vector<uint8_t> m(total,0);
    memcpy(m.data(),msg,len); m[len]=0x80; uint64_t bits=(uint64_t)len*8;
    for(int i=0;i<8;i++) m[total-1-i]=(uint8_t)(bits>>(8*i));
    for(size_t off=0;off<total;off+=64){uint32_t w[64];
        for(int i=0;i<16;i++) w[i]=(m[off+i*4]<<24)|(m[off+i*4+1]<<16)|(m[off+i*4+2]<<8)|m[off+i*4+3];
        for(int i=16;i<64;i++){uint32_t s0=ror(w[i-15],7)^ror(w[i-15],18)^(w[i-15]>>3),s1=ror(w[i-2],17)^ror(w[i-2],19)^(w[i-2]>>10);w[i]=w[i-16]+s0+w[i-7]+s1;}
        uint32_t a=h[0],b=h[1],c=h[2],d=h[3],e=h[4],f=h[5],g=h[6],hh=h[7];
        for(int i=0;i<64;i++){uint32_t S1=ror(e,6)^ror(e,11)^ror(e,25),ch=(e&f)^(~e&g),t1=hh+S1+ch+K[i]+w[i],S0=ror(a,2)^ror(a,13)^ror(a,22),mj=(a&b)^(a&c)^(b&c),t2=S0+mj;hh=g;g=f;f=e;e=d+t1;d=c;c=b;b=a;a=t1+t2;}
        h[0]+=a;h[1]+=b;h[2]+=c;h[3]+=d;h[4]+=e;h[5]+=f;h[6]+=g;h[7]+=hh;}
    for(int i=0;i<8;i++){out[i*4]=h[i]>>24;out[i*4+1]=h[i]>>16;out[i*4+2]=h[i]>>8;out[i*4+3]=h[i];}
}
static void sha256d(const uint8_t* m,size_t len,uint8_t out[32]){uint8_t t[32];sha256(m,len,t);sha256(t,32,out);}

static uint32_t CAP = 1u<<16;   // per-lane counter budget (12-bit easy demo target)

struct Hit{uint32_t counter;uint32_t nonce;bool found;};

// one worker = one lane: search residue {lane, lane+256, ...}
static Hit lane_search(int templateId,int lane){
    uint8_t hdr[80]; memset(hdr,0,80); memcpy(hdr+36,&templateId,4); uint8_t out[32];
    for(uint32_t c=0;c<CAP;c++){
        uint32_t nonce=(uint32_t)lane|(c<<8);     // low byte = lane id
        memcpy(hdr+76,&nonce,4);
        sha256d(hdr,80,out);
        if(out[31]==0 && (out[30]&0xF0)==0) return {c,nonce,true};   // top 12 bits zero
    }
    return {0,0,false};
}

int main(int argc,char**argv){
    int N = argc>1? atoi(argv[1]) : 64;       // workers
    int M = argc>2? atoi(argv[2]) : 1000;     // block templates
    long ok=0,n=0; int mn=255,mx=0;
    for(int t=0;t<M;t++){
        std::vector<Hit> hits(N);
        std::vector<std::thread> pool;
        for(int L=0;L<N;L++) pool.emplace_back([&,L]{hits[L]=lane_search(t,L);});
        for(auto&th:pool) th.join();
        Hit best{0,0,false};
        for(int L=0;L<N;L++) if(hits[L].found && (!best.found||hits[L].counter<best.counter)) best=hits[L];
        if(best.found){int lb=best.nonce&0xFF; n++; if(lb<mn)mn=lb; if(lb>mx)mx=lb;
            if(((best.nonce>>6)&1)==0 && ((best.nonce>>7)&1)==0) ok++;}
    }
    long bp = n? (ok*1000000)/n : 0;
    printf("early distributed miner: %d workers, %ld blocks mined\n",N,n);
    printf("winning nonce low byte: min=%d max=%d (= worker id)\n",mn,mx);
    printf("P(bits 6,7 = 0) = %ld/%ld = %ld.%04ld%%\n",ok,n,bp/10000,bp%10000);
    return 0;
}
