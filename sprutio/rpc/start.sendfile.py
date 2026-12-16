#!/usr/bin/env python
"""
Приём загружаемых файлов от app (UploadHandler) и запись их во временный каталог rpc.

Форк: asyncore/asynchat удалены в Python 3.12 — сервер переписан на socketserver.
Протокол прежний:
    36 байт  — размер потока (заголовок + тело), big-endian
     2 байта — длина пути, big-endian
     N байт  — путь временного файла (utf-8)
     ...     — тело файла
Новое: по окончании записи сервер отвечает b"OK\\n" (или b"ERR ...\\n"), чтобы клиент не запускал
обработку загрузки до того, как файл записан целиком.
"""
import os
import socket
import socketserver
import stat
import sys
import traceback

from config.main import TMP_DIR
from misc import helpers
from misc import logger

RPC_SENDFILE_HOST = os.getenv('FM_RPC_SENDFILE_HOST', 'localhost')
RPC_SENDFILE_PORT = int(os.getenv('FM_RPC_SENDFILE_PORT', 51600))
RPC_SENDFILE_PROGRAM_NAME = os.getenv("FM_RPC_SENDFILE_PROGRAM_NAME", 'fm-rpc-sendfile')
RPC_SENDFILE_DEFAULT_LOGFILE = os.getenv("FM_RPC_SENDFILE_LOGFILE", '../logs/%s.log' % RPC_SENDFILE_PROGRAM_NAME)
RPC_SENDFILE_TIMEOUT = int(os.getenv('FM_RPC_SENDFILE_TIMEOUT', 600))
SOCKET_SIZE_LENGTH = 36
SOCKET_HEADER_LENGTH = 2
CHUNK = 1024 * 1024


def recv_exact(sock, n):
    buf = bytearray()
    while len(buf) < n:
        chunk = sock.recv(min(CHUNK, n - len(buf)))
        if not chunk:
            raise EOFError("connection closed: got %d of %d bytes" % (len(buf), n))
        buf += chunk
    return bytes(buf)


def _root_dir(d, mode):
    """Каталог d должен быть настоящим каталогом root (не ссылкой и не созданным пользователем)."""
    try:
        os.mkdir(d, mode)
    except FileExistsError:
        pass
    st = os.lstat(d)
    if not stat.S_ISDIR(st.st_mode) or st.st_uid != 0:
        raise Exception("unsafe upload dir: %s" % d)


def _prepare_upload_dir(dirname):
    """Временная папка загрузки: <TMP>/.upload/<login>/<время>/ — цепочка каталогов root, без ссылок."""
    real = os.path.normpath(dirname)
    base = os.path.join(TMP_DIR, ".upload")
    parts = os.path.relpath(real, base).split(os.sep)
    if real == base or parts[0] in ("..", "") or len(parts) != 2:
        raise Exception("upload path outside %s: %s" % (base, dirname))
    _root_dir(base, 0o755)
    _root_dir(os.path.join(base, parts[0]), 0o755)
    os.makedirs(real, exist_ok=True)


class FileStreamHandler(socketserver.BaseRequestHandler):
    def handle(self):
        log = logger.get_logger()
        sock = self.request
        sock.settimeout(RPC_SENDFILE_TIMEOUT)
        path = None
        try:
            size = int.from_bytes(recv_exact(sock, SOCKET_SIZE_LENGTH), byteorder='big')
            header_len = int.from_bytes(recv_exact(sock, SOCKET_HEADER_LENGTH), byteorder='big')
            path = recv_exact(sock, header_len).decode('utf-8')
            body_len = size - SOCKET_HEADER_LENGTH - header_len
            if body_len < 0:
                raise ValueError("bad stream size %d for header %d" % (size, header_len))

            log.info("sendfile: receiving %s (%d bytes)", path, body_len)
            _prepare_upload_dir(os.path.dirname(path))
            left = body_len
            with open(path, 'wb') as fd:
                while left > 0:
                    chunk = sock.recv(min(CHUNK, left))
                    if not chunk:
                        raise EOFError("connection closed: %d bytes left" % left)
                    fd.write(chunk)
                    left -= len(chunk)
            sock.sendall(b"OK\n")
            log.info("sendfile: done %s", path)
        except Exception as e:
            log.error("sendfile: error for %s: %s\n%s", path, e, traceback.format_exc())
            try:
                sock.sendall(("ERR %s\n" % e).encode('utf-8', 'replace'))
            except OSError:
                pass


class Server(socketserver.ThreadingTCPServer):
    allow_reuse_address = True
    daemon_threads = True

    def server_bind(self):
        if hasattr(socket, 'SO_REUSEPORT'):
            try:
                self.socket.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEPORT, 1)
            except OSError:
                pass
        super().server_bind()


if __name__ == "__main__":
    print("FM back-end RPC server")
    print("--------------------------")
    print("HOSTNAME: %s" % helpers.get_hostname())

    try:
        logger.setup_logger(RPC_SENDFILE_DEFAULT_LOGFILE)
        print("LOGFILE: %s" % os.path.realpath(RPC_SENDFILE_DEFAULT_LOGFILE))
        server = Server((RPC_SENDFILE_HOST, RPC_SENDFILE_PORT), FileStreamHandler)
        logger.get_logger().info("LISTEN %s:%s" % server.server_address)
        sys.stdout.write("\nstarting transfer:\n")
        sys.stdout.flush()
        server.serve_forever()
    except Exception as e:
        print("Got an exception: %s" % str(e))
        print(traceback.format_exc())
        sys.exit(1)
