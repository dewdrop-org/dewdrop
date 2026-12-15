#ifndef _DEWDROP_UNISTD_H
#define _DEWDROP_UNISTD_H

#include <stddef.h>
#include <sys/types.h>

#define STDIN_FILENO  0
#define STDOUT_FILENO 1
#define STDERR_FILENO 2

#define SEEK_SET 0
#define SEEK_CUR 1
#define SEEK_END 2

#define F_OK 0
#define X_OK 1
#define W_OK 2
#define R_OK 4

ssize_t read(int fd, void *buf, size_t count);
ssize_t __libc_write(int fd, const void *buf, size_t count);
#define write(fd, buf, count) __libc_write((fd), (buf), (count))
int close(int fd);
off_t lseek(int fd, off_t offset, int whence);
int access(const char *pathname, int mode);
int unlink(const char *pathname);
int rmdir(const char *pathname);
char *getcwd(char *buf, size_t size);
int isatty(int fd);
pid_t getpid(void);
unsigned int sleep(unsigned int seconds);
int usleep(unsigned int usec);
void _exit(int status);

#endif /* _DEWDROP_UNISTD_H */
