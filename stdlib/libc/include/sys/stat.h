#ifndef _DEWDROP_SYS_STAT_H
#define _DEWDROP_SYS_STAT_H

#include <sys/types.h>

#define S_IFMT  0170000
#define S_IFDIR 0040000
#define S_IFREG 0100000
#define S_ISREG(m) (((m) & S_IFMT) == S_IFREG)
#define S_ISDIR(m) (((m) & S_IFMT) == S_IFDIR)

struct stat {
    int64_t st_size;
    unsigned int st_mode;
    unsigned int _st_pad;
    int64_t st_mtime;
};

int stat(const char *pathname, struct stat *statbuf);
int fstat(int fd, struct stat *statbuf);
int mkdir(const char *pathname, mode_t mode);

#endif /* _DEWDROP_SYS_STAT_H */
