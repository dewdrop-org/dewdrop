/* Winsock2 (ws2_32.dll) SysV <-> MS x64 ABI thunks for checked Dew networking on Windows.
 * Linked on demand only when the application uses networking symbols. */
.text

#if defined(__x86_64__)
.macro wsa name, target
    .seh_proc ddf_wsa_\name
    .globl ddf_wsa_\name
ddf_wsa_\name:
    sub $56, %rsp
    .seh_stackalloc 56
    .seh_endprologue
    mov %r8, 32(%rsp)
    mov %r9, 40(%rsp)
    mov %rcx, %r9
    mov %rdx, %r8
    mov %rsi, %rdx
    mov %rdi, %rcx
    call \target
    add $56, %rsp
    ret
    .seh_endproc
.endm
#elif defined(__aarch64__)
.macro wsa name, target
    .globl ddf_wsa_\name
ddf_wsa_\name:
    b \target
.endm
#endif

wsa startup, WSAStartup
wsa last_error, WSAGetLastError
wsa poll, WSAPoll
wsa socket, socket
wsa bind, bind
wsa listen, listen
wsa connect, connect
wsa accept, accept
wsa getsockname, getsockname
wsa getpeername, getpeername
wsa recv, recv
wsa send, send
wsa sendto, sendto
wsa recvfrom, recvfrom
wsa shutdown, shutdown
wsa setsockopt, setsockopt
wsa getsockopt, getsockopt
wsa ioctlsocket, ioctlsocket
wsa closesocket, closesocket
wsa getaddrinfo, getaddrinfo
wsa freeaddrinfo, freeaddrinfo
