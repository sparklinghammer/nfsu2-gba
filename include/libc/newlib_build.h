/* The macros agbcc's libc/Makefile gives the preprocessor when it builds
 * its newlib (CPPFLAGS: -undef, then these -D options); the wrappers in
 * src/libc/ include this first, then newlib's source from
 * include/libc/string/. The headers newlib reaches (string.h, _ansi.h,
 * sys/config.h, stddef.h, limits.h) are in include/, unchanged. */
#ifndef GUARD_NEWLIB_BUILD_H
#define GUARD_NEWLIB_BUILD_H

#define ABORT_PROVIDED 1
#define HAVE_GETTIMEOFDAY 1
#define __thumb__ 1
#define ARM_RDI_MONITOR 1
#define __GNUC__ 1
#define INTERNAL_NEWLIB 1
#define __USER_LABEL_PREFIX__

#endif /* GUARD_NEWLIB_BUILD_H */
