#include <pthread.h>

_Static_assert(sizeof(pthread_mutex_t) <= 64, "raw context has 64 bytes for pthread_mutex_t");
_Static_assert(_Alignof(pthread_mutex_t) <= 64, "raw context aligns pthread_mutex_t to 64 bytes");
_Static_assert(sizeof(pthread_cond_t) <= 64, "raw context has 64 bytes for pthread_cond_t");
_Static_assert(_Alignof(pthread_cond_t) <= 64, "raw context aligns pthread_cond_t to 64 bytes");
_Static_assert(sizeof(pthread_attr_t) <= 64, "raw context has 64 bytes for pthread_attr_t");
_Static_assert(_Alignof(pthread_attr_t) <= 64, "raw context aligns pthread_attr_t to 64 bytes");
