"""
early_miner_gpu.py -- optional CUDA (cupy) version. A real double-SHA-256 miner
where each GPU thread mines one block template using the N-lane byte-residue
partition (low byte of nonce = lane). Requires: pip install cupy-cuda12x (or 13x)
and an NVIDIA GPU.

Usage: python early_miner_gpu.py [n_blocks]    (default 40000)
Prints the fraction of winning nonces with bits 6,7 = 0 (should be 100%).
"""
import sys, numpy as np
try:
    import cupy as cp
except Exception:
    print("cupy not installed; this is the optional GPU demo. "
          "Use python/early_miner.py instead."); sys.exit(0)

CUDA = r'''
typedef unsigned int u32; typedef unsigned char u8; typedef unsigned long long u64;
__constant__ u32 K[64]={0x428a2f98,0x71374491,0xb5c0fbcf,0xe9b5dba5,0x3956c25b,0x59f111f1,0x923f82a4,0xab1c5ed5,0xd807aa98,0x12835b01,0x243185be,0x550c7dc3,0x72be5d74,0x80deb1fe,0x9bdc06a7,0xc19bf174,0xe49b69c1,0xefbe4786,0x0fc19dc6,0x240ca1cc,0x2de92c6f,0x4a7484aa,0x5cb0a9dc,0x76f988da,0x983e5152,0xa831c66d,0xb00327c8,0xbf597fc7,0xc6e00bf3,0xd5a79147,0x06ca6351,0x14292967,0x27b70a85,0x2e1b2138,0x4d2c6dfc,0x53380d13,0x650a7354,0x766a0abb,0x81c2c92e,0x92722c85,0xa2bfe8a1,0xa81a664b,0xc24b8b70,0xc76c51a3,0xd192e819,0xd6990624,0xf40e3585,0x106aa070,0x19a4c116,0x1e376c08,0x2748774c,0x34b0bcb5,0x391c0cb3,0x4ed8aa4a,0x5b9cca4f,0x682e6ff3,0x748f82ee,0x78a5636f,0x84c87814,0x8cc70208,0x90befffa,0xa4506ceb,0xbef9a3f7,0xc67178f2};
#define R(x,n) (((x)>>(n))|((x)<<(32-(n))))
__device__ void blk(const u8*p,u32*h){u32 w[64];for(int i=0;i<16;i++)w[i]=(p[i*4]<<24)|(p[i*4+1]<<16)|(p[i*4+2]<<8)|p[i*4+3];
for(int i=16;i<64;i++){u32 s0=R(w[i-15],7)^R(w[i-15],18)^(w[i-15]>>3),s1=R(w[i-2],17)^R(w[i-2],19)^(w[i-2]>>10);w[i]=w[i-16]+s0+w[i-7]+s1;}
u32 a=h[0],b=h[1],c=h[2],d=h[3],e=h[4],f=h[5],g=h[6],hh=h[7];
for(int i=0;i<64;i++){u32 S1=R(e,6)^R(e,11)^R(e,25),ch=(e&f)^(~e&g),t1=hh+S1+ch+K[i]+w[i],S0=R(a,2)^R(a,13)^R(a,22),mj=(a&b)^(a&c)^(b&c),t2=S0+mj;hh=g;g=f;f=e;e=d+t1;d=c;c=b;b=a;a=t1+t2;}
h[0]+=a;h[1]+=b;h[2]+=c;h[3]+=d;h[4]+=e;h[5]+=f;h[6]+=g;h[7]+=hh;}
__device__ void d2(const u8*hd,u8*o){u32 h[8]={0x6a09e667,0xbb67ae85,0x3c6ef372,0xa54ff53a,0x510e527f,0x9b05688c,0x1f83d9ab,0x5be0cd19};blk(hd,h);
u8 b2[64];for(int i=0;i<16;i++)b2[i]=hd[64+i];b2[16]=0x80;for(int i=17;i<64;i++)b2[i]=0;u64 bl=640;for(int i=0;i<8;i++)b2[63-i]=(bl>>(8*i))&0xff;blk(b2,h);
u8 d[64];for(int i=0;i<8;i++){d[i*4]=h[i]>>24;d[i*4+1]=h[i]>>16;d[i*4+2]=h[i]>>8;d[i*4+3]=h[i];}d[32]=0x80;for(int i=33;i<64;i++)d[i]=0;u64 b3=256;for(int i=0;i<8;i++)d[63-i]=(b3>>(8*i))&0xff;
u32 h2[8]={0x6a09e667,0xbb67ae85,0x3c6ef372,0xa54ff53a,0x510e527f,0x9b05688c,0x1f83d9ab,0x5be0cd19};blk(d,h2);
for(int i=0;i<8;i++){o[i*4]=h2[i]>>24;o[i*4+1]=h2[i]>>16;o[i*4+2]=h2[i]>>8;o[i*4+3]=h2[i];}}
extern "C" __global__ void mine(int N,int nlanes,u32 maxc,u32* outn){
  int tid=blockIdx.x*blockDim.x+threadIdx.x; if(tid>=N) return;
  u8 hd[80]; for(int i=0;i<80;i++) hd[i]=0;
  hd[36]=tid&0xff;hd[37]=(tid>>8)&0xff;hd[38]=(tid>>16)&0xff;hd[39]=(tid>>24)&0xff;
  u8 o[32]; outn[tid]=0xffffffff;
  for(u32 c=0;c<maxc;c++){ u32 lane=c % nlanes; u32 V=lane | (c<<8);
    hd[76]=V&0xff;hd[77]=(V>>8)&0xff;hd[78]=(V>>16)&0xff;hd[79]=(V>>24)&0xff;
    d2(hd,o); if(o[31]==0 && o[30]==0){ outn[tid]=V; return; } }
}
'''


def main():
    N = int(sys.argv[1]) if len(sys.argv) > 1 else 40000
    nlanes = 64
    mod = cp.RawModule(code=CUDA, options=('--std=c++11',))
    k = mod.get_function("mine")
    out = cp.full(N, 0xFFFFFFFF, dtype=cp.uint32)
    th = 256
    k(((N + th - 1) // th,), (th,), (np.int32(N), np.int32(nlanes), np.uint32(1 << 20), out))
    cp.cuda.runtime.deviceSynchronize()
    v = cp.asnumpy(out); v = v[v != 0xFFFFFFFF].astype(np.int64)
    ok = int(((v & 0xC0) == 0).sum())
    print(f"GPU early miner: {nlanes} lanes, {len(v)} blocks mined")
    print(f"winning nonce low byte: min={int((v&0xFF).min())} max={int((v&0xFF).max())}")
    print(f"P(bits 6,7 = 0) = {ok}/{len(v)} = {100.0*ok/len(v):.4f}%")


if __name__ == "__main__":
    main()
