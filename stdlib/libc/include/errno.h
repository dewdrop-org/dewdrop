#ifndef _DEWDROP_ERRNO_H
#define _DEWDROP_ERRNO_H

int *__errno_location(void);
#define errno (*__errno_location())

#define EPERM   1
#define ENOENT  2
#define ESRCH   3
#define EINTR   4
#define EIO     5
#define EBADF   9
#define EAGAIN  11
#define EWOULDBLOCK EAGAIN
#define ENOMEM  12
#define EACCES  13
#define EFAULT  14
#define EEXIST  17
#define ENOTDIR 20
#define EISDIR  21
#define EINVAL  22
#define EMFILE  24
#define ENOSPC  28
#define ESPIPE  29
#define EDOM    33
#define ERANGE  34
#define ENOSYS  38
#define ENOTEMPTY 39
#define EOVERFLOW 75

#endif /* _DEWDROP_ERRNO_H */
