#include <stdint.h>
#include <stddef.h>
int32_t dot(const int8_t*w,const int8_t*x,size_t n){
 int32_t s=0;for(size_t i=0;i<n;i++)s+=(int32_t)w[i]*x[i];return s;
}
