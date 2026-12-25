#pragma once
#include <stddef.h>
extern void *malloc(size_t), *calloc(size_t, size_t);
extern void free(void *), qsort(void *, size_t, size_t, int (*)(const void *, const void *));
