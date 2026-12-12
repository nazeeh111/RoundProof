// Independent directed MPFR enclosure. Requires nearest-even for the two casts.
#include <stdio.h>
#include <stdlib.h>
#include <stdint.h>
#include <string.h>
#include <fenv.h>
#if defined(LEGACY_MPFR) || defined(MPFR422_LP64)
// Optional reproduction path for two specific LP64 shared-library builds.
// Normal builds below use the installed mpfr.h and its ABI declarations.
typedef struct { long prec; int sign; long exp; unsigned long *limbs; } number;
_Static_assert(sizeof(long)==8 && sizeof(number)==32, "requires LP64");
typedef number mpfr_t[1];
enum {MPFR_RNDN=0, MPFR_RNDU=2, MPFR_RNDD=3};
extern void mpfr_init2(number*,long),mpfr_clear(number*);
extern int mpfr_set_d(number*,double,int),mpfr_sub(number*,number*,number*,int);
extern int mpfr_log1p(number*,number*,int),mpfr_expm1(number*,number*,int);
extern double mpfr_get_d(number*,int);
extern float mpfr_get_flt(number*,int);
extern const char *mpfr_get_version(void);
#else
#include <mpfr.h>
#endif
#ifndef ORACLE_BITS
#define ORACLE_BITS 160
#endif
int main(int argc,char **argv){
    if(argc!=5 || fesetround(FE_TONEAREST)) return 1;
#if defined(LEGACY_MPFR)
    if(strcmp(mpfr_get_version(),"2.4.2")) return 1;
#elif defined(MPFR422_LP64)
    if(strcmp(mpfr_get_version(),"4.2.2")) return 1;
#endif
    int logcase=!strcmp(argv[1],"log1pmx");
    if(!logcase && strcmp(argv[1],"expm1mx")) return 1;
    unsigned start=atoi(argv[2]),end=atoi(argv[3]);
    FILE *out=fopen(argv[4],"wb");
    if(!out || start>=end || end>(1u<<23)) return 1;
    mpfr_t x,y;
    mpfr_init2(x,ORACLE_BITS); mpfr_init2(y,ORACLE_BITS);
    for(unsigned i=start;i<end;i++){
        if(mpfr_set_d(x,(i+(1u<<23))*0x1p-38,MPFR_RNDN))return 3;
        float a[2];
        for(int j=0;j<2;j++){
            int mode=j?MPFR_RNDU:MPFR_RNDD;
            if(logcase) mpfr_log1p(y,x,mode);
            else mpfr_expm1(y,x,mode);
            mpfr_sub(y,y,x,mode);
#ifdef LEGACY_MPFR
            a[j]=(float)mpfr_get_d(y,mode);
#else
            a[j]=mpfr_get_flt(y,MPFR_RNDN);
#endif
        }
        if(memcmp(a,a+1,4) || fwrite(a,4,1,out)!=1){
            fprintf(stderr,"undecided or write failure at %u\n",i);return 2;
        }
    }
    fprintf(stderr,"MPFR %s %d bits %s [%u,%u) resolved\n",mpfr_get_version(),ORACLE_BITS,argv[1],start,end);
    mpfr_clear(x);mpfr_clear(y);
    return fclose(out)!=0;
}
