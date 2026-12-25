/* Opt-in Linux host-supported TLS provider backed by system OpenSSL (libssl + libcrypto).
 * Only linked when a Dew binary uses stdlib/tls.dew (ds_tls_*); non-TLS binaries remain
 * 100% static and zero-libc. */

#define _POSIX_C_SOURCE 200809L

#include <arpa/inet.h>
#include <errno.h>
#include <limits.h>
#include <netdb.h>
#include <poll.h>
#include <signal.h>
#include <stdatomic.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/socket.h>
#include <sys/time.h>
#include <unistd.h>

#include <openssl/bio.h>
#include <openssl/err.h>
#include <openssl/pem.h>
#include <openssl/ssl.h>
#include <openssl/x509.h>
#include <openssl/x509v3.h>

static __attribute__((constructor)) void dew_tls_ignore_sigpipe(void) {
    signal(SIGPIPE, SIG_IGN);
}

typedef struct {
    uint64_t host_ptr;
    uint32_t host_len;
    uint32_t port;
    uint32_t flags;
    uint32_t ca_len;
    uint64_t ca_ptr;
    uint64_t alpn_ptr;
    uint32_t alpn_len;
    uint32_t pad;
} DewTlsRequest;

typedef struct {
    SSL_CTX *ctx;
    SSL *ssl;
    _Atomic(int) fd;
    _Atomic(int) aborted;
} DewTlsConn;

static _Atomic(SSL_CTX *) g_default_tls_ctx = NULL;

static SSL_CTX *get_default_tls_ctx(void) {
    SSL_CTX *cached = atomic_load_explicit(&g_default_tls_ctx, memory_order_acquire);
    if (cached) return cached;

    SSL_CTX *fresh = SSL_CTX_new(TLS_client_method());
    if (!fresh) return NULL;
    if (SSL_CTX_set_min_proto_version(fresh, TLS1_2_VERSION) != 1) {
        SSL_CTX_free(fresh);
        return NULL;
    }
    SSL_CTX_set_verify(fresh, SSL_VERIFY_PEER, NULL);
    if (SSL_CTX_set_default_verify_paths(fresh) != 1) {
        SSL_CTX_free(fresh);
        return NULL;
    }

    SSL_CTX *expected = NULL;
    if (atomic_compare_exchange_strong_explicit(
            &g_default_tls_ctx, &expected, fresh,
            memory_order_acq_rel, memory_order_acquire)) {
        return fresh;
    }
    SSL_CTX_free(fresh);
    return expected;
}

static int is_ip_literal(const char *host) {
    struct in_addr v4;
    struct in6_addr v6;
    return inet_pton(AF_INET, host, &v4) == 1 || inet_pton(AF_INET6, host, &v6) == 1;
}

static int load_ca_pem(SSL_CTX *ctx, const char *pem, uint32_t pem_len) {
    if (!pem || pem_len == 0 || pem_len > (uint32_t)INT_MAX) return 0;
    BIO *bio = BIO_new_mem_buf(pem, (int)pem_len);
    if (!bio) return 0;
    X509_STORE *store = SSL_CTX_get_cert_store(ctx);
    int loaded = 0;
    while (1) {
        X509 *cert = PEM_read_bio_X509(bio, NULL, NULL, NULL);
        if (!cert) break;
        if (X509_STORE_add_cert(store, cert) == 1) loaded++;
        X509_free(cert);
    }
    ERR_clear_error();
    BIO_free(bio);
    return loaded > 0;
}

static int tcp_connect_host(const char *host, uint32_t port) {
    char port_str[16];
    snprintf(port_str, sizeof(port_str), "%u", port);
    struct addrinfo hints;
    memset(&hints, 0, sizeof(hints));
    hints.ai_socktype = SOCK_STREAM;
    hints.ai_family = AF_UNSPEC;
    struct addrinfo *res = NULL;
    if (getaddrinfo(host, port_str, &hints, &res) != 0 || !res) return -1;
    int fd = -1;
    for (struct addrinfo *it = res; it; it = it->ai_next) {
        int s = socket(it->ai_family, it->ai_socktype | SOCK_CLOEXEC, it->ai_protocol);
        if (s < 0) continue;
        struct timeval tv;
        tv.tv_sec = 30;
        tv.tv_usec = 0;
        setsockopt(s, SOL_SOCKET, SO_RCVTIMEO, &tv, sizeof(tv));
        setsockopt(s, SOL_SOCKET, SO_SNDTIMEO, &tv, sizeof(tv));
        int rc = connect(s, it->ai_addr, it->ai_addrlen);
        if (rc < 0 && errno == EINTR) {
            struct pollfd pfd;
            pfd.fd = s;
            pfd.events = POLLOUT;
            pfd.revents = 0;
            int prc;
            do {
                prc = poll(&pfd, 1, 30000);
            } while (prc < 0 && errno == EINTR);
            if (prc > 0) {
                int so_err = 0;
                socklen_t so_len = (socklen_t)sizeof(so_err);
                if (getsockopt(s, SOL_SOCKET, SO_ERROR, &so_err, &so_len) == 0 && so_err == 0) {
                    rc = 0;
                }
            }
        }
        if (rc == 0) {
            fd = s;
            break;
        }
        close(s);
    }
    freeaddrinfo(res);
    return fd;
}

int32_t dd_tls_prov_connect(uint64_t req_addr, uint64_t out_handle_addr) {
    const DewTlsRequest *req = (const DewTlsRequest *)(uintptr_t)req_addr;
    uint64_t *out_handle = (uint64_t *)(uintptr_t)out_handle_addr;
    const char *host = (const char *)(uintptr_t)req->host_ptr;
    if (!host || req->host_len == 0 || req->port == 0 || req->port > 65535) return -6;

    int fd = tcp_connect_host(host, req->port);
    if (fd < 0) return -9; /* ConnectionRefused / unreachable */

    int insecure = (req->flags & 2u) != 0;
    int has_custom_ca = (req->ca_ptr && req->ca_len > 0);
    int owns_ctx = 0;
    SSL_CTX *ctx = NULL;

    if (!insecure && !has_custom_ca) {
        ctx = get_default_tls_ctx();
        if (!ctx) {
            close(fd);
            return -17;
        }
    } else {
        ctx = SSL_CTX_new(TLS_client_method());
        if (!ctx) {
            close(fd);
            return -17;
        }
        owns_ctx = 1;
        if (SSL_CTX_set_min_proto_version(ctx, TLS1_2_VERSION) != 1) {
            SSL_CTX_free(ctx);
            close(fd);
            return -17;
        }
        if (insecure) {
            SSL_CTX_set_verify(ctx, SSL_VERIFY_NONE, NULL);
        } else {
            SSL_CTX_set_verify(ctx, SSL_VERIFY_PEER, NULL);
            if (!load_ca_pem(ctx, (const char *)(uintptr_t)req->ca_ptr, req->ca_len)) {
                SSL_CTX_free(ctx);
                close(fd);
                return -17;
            }
        }
    }

    SSL *ssl = SSL_new(ctx);
    if (!ssl) {
        if (owns_ctx) SSL_CTX_free(ctx);
        close(fd);
        return -17;
    }

    if (req->alpn_ptr && req->alpn_len > 0 && req->alpn_len <= 255) {
        /* Build single-protocol wire format: [len][bytes...] */
        unsigned char wire[256];
        wire[0] = (unsigned char)req->alpn_len;
        memcpy(wire + 1, (const void *)(uintptr_t)req->alpn_ptr, req->alpn_len);
        if (SSL_set_alpn_protos(ssl, wire, req->alpn_len + 1) != 0) {
            SSL_free(ssl);
            if (owns_ctx) SSL_CTX_free(ctx);
            close(fd);
            return -17;
        }
    }

    int is_ip = is_ip_literal(host);
    if (!is_ip) {
        if (SSL_set_tlsext_host_name(ssl, host) != 1) {
            SSL_free(ssl);
            if (owns_ctx) SSL_CTX_free(ctx);
            close(fd);
            return -17;
        }
    }
    if (!insecure) {
        X509_VERIFY_PARAM *param = SSL_get0_param(ssl);
        if (!param) {
            SSL_free(ssl);
            if (owns_ctx) SSL_CTX_free(ctx);
            close(fd);
            return -17;
        }
        if (is_ip) {
            if (X509_VERIFY_PARAM_set1_ip_asc(param, host) != 1) {
                SSL_free(ssl);
                if (owns_ctx) SSL_CTX_free(ctx);
                close(fd);
                return -17;
            }
        } else {
            X509_VERIFY_PARAM_set_hostflags(param, X509_CHECK_FLAG_NO_PARTIAL_WILDCARDS);
            if (X509_VERIFY_PARAM_set1_host(param, host, req->host_len) != 1) {
                SSL_free(ssl);
                if (owns_ctx) SSL_CTX_free(ctx);
                close(fd);
                return -17;
            }
        }
    }

    if (SSL_set_fd(ssl, fd) != 1) {
        SSL_free(ssl);
        if (owns_ctx) SSL_CTX_free(ctx);
        close(fd);
        return -17;
    }
    int rc = 0;
    for (;;) {
        ERR_clear_error();
        errno = 0;
        rc = SSL_connect(ssl);
        if (rc == 1) break;
        int err = SSL_get_error(ssl, rc);
        if (err == SSL_ERROR_SYSCALL && errno == EINTR) continue;
        break;
    }
    if (rc != 1) {
        ERR_clear_error();
        SSL_free(ssl);
        if (owns_ctx) SSL_CTX_free(ctx);
        close(fd);
        return -17; /* TlsError */
    }

    DewTlsConn *conn = (DewTlsConn *)malloc(sizeof(DewTlsConn));
    if (!conn) {
        SSL_shutdown(ssl);
        SSL_free(ssl);
        if (owns_ctx) SSL_CTX_free(ctx);
        close(fd);
        return -8;
    }
    conn->ctx = owns_ctx ? ctx : NULL;
    conn->ssl = ssl;
    atomic_init(&conn->fd, fd);
    atomic_init(&conn->aborted, 0);
    *out_handle = (uint64_t)(uintptr_t)conn;
    return 0;
}

int32_t dd_tls_prov_read(uint64_t handle, uint64_t out_addr, uint32_t count) {
    DewTlsConn *conn = (DewTlsConn *)(uintptr_t)handle;
    if (!conn || !conn->ssl) return -12;
    if (count == 0) return 0;
    int req = count > 2147483647u ? 2147483647 : (int)count;
    int got, err;
    for (;;) {
        ERR_clear_error();
        errno = 0;
        got = SSL_read(conn->ssl, (void *)(uintptr_t)out_addr, req);
        if (got > 0) return (int32_t)got;
        err = SSL_get_error(conn->ssl, got);
        if (err == SSL_ERROR_SYSCALL && errno == EINTR) continue;
        break;
    }
    if (err == SSL_ERROR_ZERO_RETURN) return 0;
    if (err == SSL_ERROR_WANT_READ || err == SSL_ERROR_WANT_WRITE) return -4;
    if (err == SSL_ERROR_SYSCALL) {
        if (errno == EAGAIN || errno == EWOULDBLOCK) return -4;
        if (errno == ECONNRESET || errno == ECONNABORTED) return -10;
        if (errno == 0) return -5; /* UnexpectedEof: truncated without TLS close_notify */
        return -17;
    }
    if (err == SSL_ERROR_SSL) {
        unsigned long ssl_err = ERR_peek_error();
        ERR_clear_error();
#ifdef SSL_R_UNEXPECTED_EOF_WHILE_READING
        if (ERR_GET_REASON(ssl_err) == SSL_R_UNEXPECTED_EOF_WHILE_READING) {
            return -5; /* UnexpectedEof: truncated without TLS close_notify */
        }
#else
        (void)ssl_err;
#endif
    }
    return -17;
}

int32_t dd_tls_prov_write(uint64_t handle, uint64_t in_addr, uint32_t count) {
    DewTlsConn *conn = (DewTlsConn *)(uintptr_t)handle;
    if (!conn || !conn->ssl) return -12;
    if (count == 0) return 0;
    int req = count > 2147483647u ? 2147483647 : (int)count;
    int wrote, err;
    for (;;) {
        ERR_clear_error();
        errno = 0;
        wrote = SSL_write(conn->ssl, (const void *)(uintptr_t)in_addr, req);
        if (wrote > 0) return (int32_t)wrote;
        err = SSL_get_error(conn->ssl, wrote);
        if (err == SSL_ERROR_SYSCALL && errno == EINTR) continue;
        break;
    }
    if (err == SSL_ERROR_WANT_READ || err == SSL_ERROR_WANT_WRITE) return -4;
    if (err == SSL_ERROR_SYSCALL) {
        if (errno == EPIPE) return -7;
        if (errno == EAGAIN || errno == EWOULDBLOCK) return -4;
        if (errno == ECONNRESET || errno == ECONNABORTED) return -10;
    }
    ERR_clear_error();
    return -17;
}

int32_t dd_tls_prov_shutdown(uint64_t handle) {
    DewTlsConn *conn = (DewTlsConn *)(uintptr_t)handle;
    if (!conn || !conn->ssl) return -12;
    int rc, err;
    for (;;) {
        ERR_clear_error();
        errno = 0;
        rc = SSL_shutdown(conn->ssl);
        if (rc >= 0) return 0;
        err = SSL_get_error(conn->ssl, rc);
        if (err == SSL_ERROR_SYSCALL && errno == EINTR) continue;
        break;
    }
    if (err == SSL_ERROR_WANT_READ || err == SSL_ERROR_WANT_WRITE) return -4;
    if (err == SSL_ERROR_SYSCALL && (errno == EAGAIN || errno == EWOULDBLOCK)) return -4;
    ERR_clear_error();
    return -17;
}

int32_t dd_tls_prov_alpn(uint64_t handle, uint64_t out_addr, uint32_t max_len) {
    DewTlsConn *conn = (DewTlsConn *)(uintptr_t)handle;
    if (!conn || !conn->ssl) return -12;
    const unsigned char *proto = NULL;
    unsigned int len = 0;
    SSL_get0_alpn_selected(conn->ssl, &proto, &len);
    if (!proto || len == 0) return 0;
    uint32_t copy = len < max_len ? len : max_len;
    memcpy((void *)(uintptr_t)out_addr, proto, copy);
    return (int32_t)copy;
}

/* Thread-safe abort for closing while another thread is blocked inside SSL_read/SSL_write.
 * Does NOT touch conn->ssl (OpenSSL SSL* is not thread-safe); only shuts down the underlying
 * socket fd so any in-flight blocking syscall wakes up immediately. */
int32_t dd_tls_prov_abort(uint64_t handle) {
    DewTlsConn *conn = (DewTlsConn *)(uintptr_t)handle;
    if (!conn) return -6;
    atomic_store_explicit(&conn->aborted, 1, memory_order_release);
    int fd = atomic_load_explicit(&conn->fd, memory_order_acquire);
    if (fd < 0) return -6;
    if (shutdown(fd, SHUT_RDWR) != 0 && errno != ENOTCONN && errno != EBADF) {
        return -6;
    }
    return 0;
}

int32_t dd_tls_prov_close(uint64_t handle) {
    DewTlsConn *conn = (DewTlsConn *)(uintptr_t)handle;
    if (!conn) return -6;
    int was_aborted = atomic_load_explicit(&conn->aborted, memory_order_acquire);
    if (conn->ssl) {
        if (!was_aborted) {
            SSL_shutdown(conn->ssl);
        }
        SSL_free(conn->ssl);
    }
    if (conn->ctx) SSL_CTX_free(conn->ctx);
    int fd = atomic_exchange_explicit(&conn->fd, -1, memory_order_acq_rel);
    if (fd >= 0) close(fd);
    free(conn);
    return 0;
}
