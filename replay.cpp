// RP1 arithmetic checker. All numerical proof operations are integer operations.
#include <algorithm>
#include <cstdint>
#include <iostream>
#include <vector>
using U=__uint128_t;
using I=__int128_t;
constexpr I one=I(1)<<76;
constexpr unsigned N=1<<23;
static void require(bool b){ if(!b){std::cerr<<"failed obligation\n";std::exit(1);} }
static unsigned width(U x){
    uint64_t h=x>>64;
    return h ? 128-__builtin_clzll(h) : x ? 64-__builtin_clzll((uint64_t)x) : 0;
}
static U mag(I x){return x<0 ? -x : x;}
static U rn(U x,unsigned p){
    int k=int(width(x))-int(p);
    if(k<=0)return x;
    U mask=(U(1)<<k)-1;
    return (x+(mask>>1)+((x>>k)&1))&~mask;
}
static I rounded(I x){return x<0 ? -I(rn(-x,53)) : I(rn(x,53));}
// x=m*2^-38. a,b and result in units 2^-76. Product and sum in 2^-114.
static I step(I a,unsigned m,I b,bool fused){
    I v=a*m;
    I s=rounded((fused?v:rounded(v))+b*(I(1)<<38));
    require(s%(I(1)<<38)==0);
    return s/(I(1)<<38);
}
// Exactly decode a normal constant with modulus in [2^-8,1).
static I coeff(uint64_t u){
    int e=((u>>52)&2047)-1023;
    require(e>=-8 && e<=-1);
    I a=I((u&((1ULL<<52)-1))+(1ULL<<52))<<(e+24);
    return (u>>63)?-a:a;
}
// Factor out x^2. Bound the omitted series and truncations by 16 Q76 units.
static I center(unsigned m,bool logcase){
    I t=one/2, sum=logcase?-t:t;
    for(int k=3;k<=7;k++){
        t=t*m*(logcase?k-1:1)/(I(k)<<38);
        sum+=(logcase && !(k&1))?-t:t;
    }
    return sum;
}
struct Block{
    unsigned slow=0,wrong=0,risk=0;
    uint64_t maxerr=0,minmargin=UINT64_MAX;
};
int main(){
    // Each process is a fresh session. Only the target enclosures survive a graph change.
    std::vector<I> refs[2];
    unsigned l,flags,r;
    uint64_t ua,ub,ud,ue;
    while(std::cin>>l>>flags>>r>>ua>>ub>>ud>>ue){
        require(l<2 && flags<16 && r<=2047);
        I a=coeff(ua),b=coeff(ub),d=coeff(ud),e=coeff(ue),h=l?-one/2:one/2;
        require(mag(a-one/(l?3:6))<one/1000 && mag(b-one/(l?3:6))<one/1000);
        require(mag(d-(l?-one/4:one/24))<one/1000 && mag(e-one/(l?5:120))<one/1000);
        auto &ref=refs[l];
        bool reuse=!ref.empty();
        if(!reuse){
            ref.resize(N);
            for(unsigned i=0;i<N;i++)ref[i]=center(i+N,l);
        }
        Block blocks[32];
        for(unsigned i=0;i<N;i++){
            unsigned m=N+i;
            U z=uint64_t(m)*m;
            U low=(mag(ref[i])-16)*z, high=(mag(ref[i])+16)*z;
            U goal=rn(low,24);
            require(goal==rn(high,24));
            // The square is exact. Multiplication by a Q76 factor gives Q152.
            I f=step(a,m,h,flags&1);
            require((f<0)==bool(l));
            U y=rn(z*mag(f),53);
            unsigned k=width(y)-53;
            U ulp=U(1)<<k;
            unsigned tail=(y>>k)&0x1fffffff;
            unsigned bin=tail>>13;
            bool slow=unsigned(bin-32768+r)<=2*r;
            U err=std::max(y>low?y-low:low-y,y>high?y-high:high-y);
            U dist=U(tail>268435456?tail-268435456:268435456-tail)*ulp;
            bool risk=dist<=err;
            Block &s=blocks[i/(N/32)];
            s.risk+=risk;
            s.wrong+=rn(y,24)!=goal;
            s.maxerr=std::max(s.maxerr,uint64_t((err+ulp-1)>>k));
            if(slow){
                s.slow++;
                I g=step(e,m,d,flags&2);
                g=step(g,m,b,flags&4);
                g=step(g,m,h,flags&8);
                require((g<0)==bool(l));
                y=rn(z*mag(g),53);
            }else{
                require(!risk);
                s.minmargin=std::min(s.minmargin,uint64_t((dist-err)>>k));
            }
            require(rn(y,24)==goal);
        }
        std::cout<<reuse;
        for(auto s:blocks)std::cout<<" "<<s.slow<<" "<<s.wrong<<" "<<s.risk<<" "<<s.maxerr<<" "<<s.minmargin;
        std::cout<<std::endl;
    }
}
