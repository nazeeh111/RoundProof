// Native Darwin arm64 measurements. No fast-math. Each call uses the same ABI.
#include <dlfcn.h>
#include <math.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>

enum { N=8388608, K=65536, REPS=32, TRIALS=7 };
typedef float (*fn)(float);
extern float cr_log1pf(float),cr_expm1f(float);
static float ref[N],input[K],out[K];
static volatile float sink;
static uint32_t asu(float x){uint32_t u;memcpy(&u,&x,4);return u;}
static float asf(uint32_t u){float x;memcpy(&x,&u,4);return x;}
static float identity(float x){return x;}
static float l32(float x){return log1pf(x)-x;}
static float e32(float x){return expm1f(x)-x;}
static float lc(float x){return cr_log1pf(x)-x;}
static float ec(float x){return cr_expm1f(x)-x;}
static float l64(float x){return (float)(log1p(x)-x);}
static float e64(float x){return (float)(expm1(x)-x);}
// Small-argument atanh series through r^9 as in R's pgamma algorithm.
static float series(float x){
    double r=x/(2.+x),t=r*r;
    double p=2./9;
    for(int k=7;k>=3;k-=2)p=p*t+2./k;
    return (float)(r*(p*t-x));
}
static float full_l(float u){
    double x=u;
    return x*x*fma(x,fma(x,fma(x,1./5,-.25),1./3),-.5);
}
static float full_e(float u){
    double x=u;
    return x*x*fma(x,fma(x,fma(x,1./120,1./24),1./6),.5);
}
static void check(int ok){if(!ok){fprintf(stderr,"benchmark precondition failed\n");exit(1);}}
static size_t bytes;
static fn load(const char *name,const char *mode,const char *prefix){
    char path[256],sym[128];
    snprintf(path,sizeof path,"work/%s%s-%s.dylib",prefix,name,mode);
    void *h=dlopen(path,RTLD_LOCAL|RTLD_NOW);
    check(h!=NULL);
    snprintf(sym,sizeof sym,"rp_%s",name);
    fn f=(fn)dlsym(h,sym);
    snprintf(path,sizeof path,"proofs/%s%s-%s.bin",prefix,name,mode);
    FILE *file=fopen(path,"rb");
    check(file && f);
    unsigned char buf[193];
    size_t n=fread(buf,1,sizeof buf,file);
    check(feof(file) && n>=100 && n<=192 && !memcmp((const void*)f,buf,n));
    bytes=n;
    fclose(file);
    return f;
}
static double now(clockid_t clock){
    struct timespec t;
    check(clock_gettime(clock,&t)==0);
    return 1e9*t.tv_sec+t.tv_nsec;
}
static int compare(const void *a,const void *b){
    double x=*(const double*)a,y=*(const double*)b;
    return (x>y)-(x<y);
}
static double median(double *a){
    qsort(a,TRIALS,sizeof *a,compare);
    return a[TRIALS/2]/(K*REPS);
}
__attribute__((noinline))
static void run(const char *target,const char *label,fn f,int must){
    uint64_t state;
    __asm__ volatile("mrs %0, fpcr":"=r"(state));
    check(state==0);
    unsigned bad=0,first=0;
    if(f!=identity){
        for(unsigned i=0;i<N;i++){
            if(asu(f(asf(0x38000000+i)))!=asu(ref[i])){
                if(!bad)first=0x38000000+i;
                bad++;
            }
        }
        check(!must || !bad);
    }
    double a[TRIALS],b[TRIALS],ca[TRIALS],cb[TRIALS];
    for(int t=0;t<TRIALS;t++){
        double start=now(CLOCK_MONOTONIC);
        double cpu=now(CLOCK_THREAD_CPUTIME_ID);
        for(int r=0;r<REPS;r++)
            for(int i=0;i<K;i++)out[i]=f(input[i]);
        ca[t]=now(CLOCK_THREAD_CPUTIME_ID)-cpu;
        a[t]=now(CLOCK_MONOTONIC)-start;
        sink=out[t];
        unsigned u=12345;
        start=now(CLOCK_MONOTONIC);
        cpu=now(CLOCK_THREAD_CPUTIME_ID);
        for(int i=0;i<K*REPS;i++){
            float y=f(asf(0x38000000+(u&0x7fffff)));
            u=asu(y)*2654435761u+i;
        }
        cb[t]=now(CLOCK_THREAD_CPUTIME_ID)-cpu;
        b[t]=now(CLOCK_MONOTONIC)-start;
        sink=asf(u);
        fprintf(stderr,"%s,%s,%d,%.0f,%.0f,%.0f,%.0f\n",target,label,t,a[t],b[t],ca[t],cb[t]);
    }
    printf("%s,%s,%u,%08x,%.3f,%.3f,%.3f,%.3f,%zu\n",target,label,bad,first,
           median(a),median(b),median(ca),median(cb),must?bytes:0);
    fflush(stdout);
}
int main(void){
    uint64_t state;
    __asm__ volatile("mrs %0, fpcr":"=r"(state));
    check(state==0);
    for(unsigned i=0;i<K;i++)input[i]=asf(0x38000000+((i*2654435761u)&0x7fffff));
    puts("target,method,errors,first_bad_bits,ns_independent,ns_chain,cpu_independent,cpu_chain,certified_bytes");
    fprintf(stderr,"target,method,trial,wall_independent_ns,wall_chain_ns,cpu_independent_ns,cpu_chain_ns\n");
    for(int l=1;l>=0;l--){
        const char *name=l?"log1pmx":"expm1mx";
        char path[128];
        snprintf(path,sizeof path,"work/%s.oracle",name);
        FILE *f=fopen(path,"rb");
        check(f && fread(ref,4,N,f)==N && fgetc(f)==EOF);
        fclose(f);
        run(name,"control",identity,0);
        run(name,"RP-fast",load(name,"fast",""),1);
        run(name,"RP-off",load(name,"off",""),1);
        run(name,"tight-fast",load(name,"fast","tight/"),1);
        run(name,"tight-off",load(name,"off","tight/"),1);
        run(name,"always-quintic",l?full_l:full_e,0);
        run(name,"Apple-f32",l?l32:e32,0);
        run(name,"Apple-f64",l?l64:e64,0);
        run(name,"CORE-f32",l?lc:ec,0);
        if(l)run(name,"atanh-series",series,0);
    }
}
