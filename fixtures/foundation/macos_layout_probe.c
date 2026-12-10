#include <dirent.h>
#include <errno.h>
#include <fcntl.h>
#include <netdb.h>
#include <netinet/in.h>
#include <netinet/tcp.h>
#include <poll.h>
#include <pthread.h>
#include <stddef.h>
#include <sys/resource.h>
#include <sys/socket.h>
#include <sys/stat.h>
#include <time.h>
#include <unistd.h>

_Static_assert(sizeof(pthread_mutex_t) <= 64, "raw context has 64 bytes for pthread_mutex_t");
_Static_assert(_Alignof(pthread_mutex_t) <= 64, "raw context aligns pthread_mutex_t to 64 bytes");
_Static_assert(sizeof(pthread_cond_t) <= 64, "raw context has 64 bytes for pthread_cond_t");
_Static_assert(_Alignof(pthread_cond_t) <= 64, "raw context aligns pthread_cond_t to 64 bytes");
_Static_assert(sizeof(pthread_attr_t) <= 64, "raw context has 64 bytes for pthread_attr_t");
_Static_assert(_Alignof(pthread_attr_t) <= 64, "raw context aligns pthread_attr_t to 64 bytes");

/* Darwin fcntl/open constants used by runtime/checked/stdlib_io_macos.dew and macos_abi.S */
_Static_assert(AT_FDCWD == -2, "AT_FDCWD must be -2 on Darwin");
_Static_assert(AT_REMOVEDIR == 0x80, "AT_REMOVEDIR must be 0x80 on Darwin");
_Static_assert(O_RDONLY == 0 && O_WRONLY == 1 && O_RDWR == 2, "open mode flags");
_Static_assert(O_NONBLOCK == 4 && O_APPEND == 8, "O_NONBLOCK/O_APPEND");
_Static_assert(O_CREAT == 0x200 && O_TRUNC == 0x400 && O_EXCL == 0x800, "O_CREAT/O_TRUNC/O_EXCL");
_Static_assert(O_DIRECTORY == 0x100000 && O_CLOEXEC == 0x1000000, "O_DIRECTORY/O_CLOEXEC");
_Static_assert(F_SETFD == 2 && F_GETFL == 3 && F_SETFL == 4 && F_DUPFD_CLOEXEC == 67, "fcntl cmds");
_Static_assert(FD_CLOEXEC == 1, "FD_CLOEXEC");
_Static_assert(SEEK_SET == 0 && SEEK_CUR == 1 && SEEK_END == 2, "SEEK_* constants");

/* Darwin clock constants */
_Static_assert(CLOCK_REALTIME == 0 && CLOCK_MONOTONIC == 6, "Darwin clock IDs");
_Static_assert(sizeof(struct timespec) == 16 && offsetof(struct timespec, tv_sec) == 0 &&
               offsetof(struct timespec, tv_nsec) == 8, "timespec layout");

/* Darwin 64-bit struct stat layout */
_Static_assert(sizeof(struct stat) == 144, "Darwin 64-bit struct stat size");
_Static_assert(offsetof(struct stat, st_dev) == 0 && sizeof(((struct stat *)0)->st_dev) == 4, "st_dev layout");
_Static_assert(offsetof(struct stat, st_mode) == 4 && sizeof(((struct stat *)0)->st_mode) == 2, "st_mode layout");
_Static_assert(offsetof(struct stat, st_ino) == 8 && sizeof(((struct stat *)0)->st_ino) == 8, "st_ino layout");
_Static_assert(offsetof(struct stat, st_mtimespec) == 48, "st_mtimespec offset");
_Static_assert(offsetof(struct stat, st_size) == 96 && sizeof(((struct stat *)0)->st_size) == 8, "st_size layout");

/* Darwin 64-bit struct dirent layout */
_Static_assert(offsetof(struct dirent, d_namlen) == 18, "d_namlen offset");
_Static_assert(offsetof(struct dirent, d_type) == 20, "d_type offset");
_Static_assert(offsetof(struct dirent, d_name) == 21, "d_name offset");
_Static_assert(DT_DIR == 4 && DT_REG == 8 && DT_LNK == 10, "DT_* constants");

/* Darwin rusage & pollfd layouts */
_Static_assert(offsetof(struct rusage, ru_maxrss) == 32 && sizeof(((struct rusage *)0)->ru_maxrss) == 8 &&
               sizeof(struct rusage) <= 160, "rusage layout");
_Static_assert(sizeof(struct pollfd) == 8 && offsetof(struct pollfd, events) == 4 &&
               offsetof(struct pollfd, revents) == 6, "pollfd layout");
_Static_assert(POLLIN == 1 && POLLOUT == 4 && POLLERR == 8 && POLLHUP == 16 && POLLNVAL == 32, "POLL* flags");

/* Darwin socket / addrinfo layouts and constants */
_Static_assert(AF_INET == 2 && AF_INET6 == 30, "AF_INET/AF_INET6");
_Static_assert(SOCK_STREAM == 1 && SOCK_DGRAM == 2, "SOCK_STREAM/SOCK_DGRAM");
_Static_assert(SHUT_RD == 0 && SHUT_WR == 1 && SHUT_RDWR == 2, "SHUT_* constants");
_Static_assert(sizeof(socklen_t) == 4, "socklen_t size");
_Static_assert(SOL_SOCKET == 0xffff && SO_REUSEADDR == 4 && SO_ERROR == 0x1007 && SO_NOSIGPIPE == 0x1022, "SO_*");
_Static_assert(IPPROTO_TCP == 6 && TCP_NODELAY == 1, "TCP_NODELAY");
_Static_assert(sizeof(struct sockaddr_in) == 16 && offsetof(struct sockaddr_in, sin_family) == 1 &&
               offsetof(struct sockaddr_in, sin_port) == 2 && offsetof(struct sockaddr_in, sin_addr) == 4, "sockaddr_in");
_Static_assert(sizeof(struct sockaddr_in6) == 28 && offsetof(struct sockaddr_in6, sin6_family) == 1 &&
               offsetof(struct sockaddr_in6, sin6_port) == 2 && offsetof(struct sockaddr_in6, sin6_addr) == 8, "sockaddr_in6");
_Static_assert(sizeof(struct addrinfo) == 48 && offsetof(struct addrinfo, ai_family) == 4 &&
               offsetof(struct addrinfo, ai_socktype) == 8 && offsetof(struct addrinfo, ai_addrlen) == 16 &&
               offsetof(struct addrinfo, ai_addr) == 32 && offsetof(struct addrinfo, ai_next) == 40, "addrinfo");

/* Darwin errno values */
_Static_assert(EPERM == 1 && ENOENT == 2 && EINTR == 4 && EBADF == 9 && EACCES == 13, "core errnos");
_Static_assert(EEXIST == 17 && ENOTDIR == 20 && EISDIR == 21 && EINVAL == 22 && EMFILE == 24, "fs errnos");
_Static_assert(ENOSPC == 28 && EPIPE == 32 && ERANGE == 34, "io errnos");
_Static_assert(EAGAIN == 35 && EWOULDBLOCK == 35 && EINPROGRESS == 36, "EAGAIN/EINPROGRESS");
_Static_assert(EADDRINUSE == 48 && EADDRNOTAVAIL == 49 && ECONNABORTED == 53 && ECONNRESET == 54, "net errnos");
_Static_assert(ENOTCONN == 57 && ETIMEDOUT == 60 && ECONNREFUSED == 61 && ENAMETOOLONG == 63, "net/path errnos");
_Static_assert(ENOTEMPTY == 66 && ENOSYS == 78 && ENOTSUP == 45 && EOPNOTSUPP == 102, "fs/sys errnos");
