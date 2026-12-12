// Numerical comparison only. Share RP1's integer semantics, without certifying
// the compiler's output for these alternative expressions.
#include "work/arithmetic.hpp"
#include <cstring>
static I exact(double v){
    uint64_t u;
    std::memcpy(&u,&v,8);
    return coeff(u);
}
int main(){
    std::cout<<"target,always_quintic_errors,taylor_cubic_errors,guard_radius,guard_count\n";
    for(int l:{1,0}){
        I h=l?-one/2:one/2,b=exact(l?1./3:1./6);
        I d=exact(l?-0.25:1./24),e=exact(l?1./5:1./120);
        unsigned errors=0,miss=0,radius=0;
        std::vector<unsigned> hist(32769);
        for(unsigned m=N;m<2*N;++m){
            U z=uint64_t(m)*m;
            U lo=(mag(center(m,l))-16)*z,hi=lo+32*z;
            U goal=rn(lo,24);
            require(goal==rn(hi,24));
            I q=step(step(step(e,m,d,true),m,b,true),m,h,true);
            errors+=rn(rn(mag(q)*z,53),24)!=goal;
            U y=rn(mag(step(b,m,h,true))*z,53);
            miss+=rn(y,24)!=goal;
            int shift=width(y)-53;
            unsigned tail=(y>>shift)&0x1fffffff;
            unsigned bin=tail>>13;
            ++hist[std::abs(int(bin)-32768)];
            U err=std::max(y>lo?y-lo:lo-y,y>hi?y-hi:hi-y);
            radius=std::max(radius,unsigned((err+(U(8192)<<shift)-1)>>(shift+13)));
        }
        unsigned count=0;
        for(unsigned j=0;j<=radius;j++)count+=hist[j];
        std::cout<<(l?"log1pmx":"expm1mx")<<","<<errors<<","<<miss<<","<<radius<<","<<count<<"\n";
    }
}
