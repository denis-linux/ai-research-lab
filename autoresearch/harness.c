#define _POSIX_C_SOURCE 200809L
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <time.h>
#include <limits.h>
extern int32_t dot(const int8_t *w,const int8_t *x,size_t n);
static uint32_t rng=123;
static uint32_t rnd(void){rng^=rng<<13;rng^=rng>>17;rng^=rng<<5;return rng;}
static int32_t ref(const int8_t*w,const int8_t*x,size_t n){int32_t s=0;for(size_t i=0;i<n;i++)s+=(int32_t)w[i]*x[i];return s;}
static double now(void){struct timespec t;clock_gettime(CLOCK_MONOTONIC,&t);return t.tv_sec+t.tv_nsec*1e-9;}
int main(int argc,char**argv){
 if(argc>1)rng=(uint32_t)strtoul(argv[1],0,10)|1;
 enum{N=65536,R=64}; int8_t *w=malloc(N+64),*x=malloc(N+64);
 if(!w||!x)return 2;
 for(int k=0;k<400;k++){
 size_t n=k<70?(size_t)k:rnd()%N;
 size_t a=rnd()%32,b=rnd()%32;
 for(size_t i=0;i<n;i++){w[a+i]=(int8_t)(rnd()%3)-1;x[b+i]=(int8_t)((int)(rnd()%256)-128);}
 if(dot(w+a,x+b,n)!=ref(w+a,x+b,n)){fprintf(stderr,"Mismatch n=%zu\n",n);return 3;}
 }
 size_t sizes[]={256,4096,65536}; volatile int64_t sink=0;
 for(int k=0;k<3;k++){
 size_t n=sizes[k];for(size_t i=0;i<n;i++){w[i]=(int8_t)(rnd()%3)-1;x[i]=(int8_t)((int)(rnd()%256)-128);}
 int loops= (int)(16000000/n);
 for(int j=0;j<R;j++)sink+=dot(w,x,n);
 double t=now();for(int j=0;j<loops;j++){x[j%n]=(int8_t)((j%256)-128);sink+=dot(w,x,n);}
 double elapsed=now()-t;
 printf("%zu %.9f\n",n,elapsed/loops);
 }
 free(w);free(x);return 0;
}
