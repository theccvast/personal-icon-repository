"""A-004 Fake Remote HTTP Server 测试工具。

后续 Remote Fetch、Provider Materialization、URL Import 共用：在测试内启动
标准库 ThreadingHTTPServer，绑定 127.0.0.1 随机端口，按路由表构造可控响应。

注意：本工具不处理 SSRF。调用方若把 URL 指向 127.0.0.1，需自行应对
``_validate_remote_host`` 对 loopback 的拦截（例如 monkeypatch 该函数返回
{"127.0.0.1"}）。
"""

import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


class _Server(ThreadingHTTPServer):
    daemon_threads = True


class _Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.0"

    def do_GET(self):
        spec = self.server.fake_remote._routes.get(self.path)
        if spec is None:
            self.send_response(404)
            self.end_headers()
            return
        if spec["hang"]:
            time.sleep(spec["hang_pause"])
            return

        self.send_response(spec["status"])
        headers = dict(spec["headers"])
        if spec["stream"] is None and "Content-Length" not in headers:
            headers["Content-Length"] = str(len(spec["body"]))
        for key, value in headers.items():
            self.send_header(key, value)
        self.end_headers()

        if spec["stream"] is not None:
            for chunk in spec["stream"]:
                if chunk:
                    self.wfile.write(chunk)
        elif spec["body"]:
            self.wfile.write(spec["body"])
        self.wfile.flush()

    def log_message(self, *args):
        pass


class FakeRemote:
    """可复用的本地 HTTP 测试服务器。

    用于构造 A-004 约定的 9 类远端响应。绑定 127.0.0.1 随机端口。

    用法::

        with FakeRemote() as server:
            server.route("/a", status=200, body=b"ok")
            url = server.url("/a")
    """

    def __init__(self, host="127.0.0.1", hang_pause=1.0):
        self._host = host
        self._hang_pause = hang_pause
        self._routes = {}
        self._server = None
        self._thread = None

    def start(self):
        """启动服务器；重复调用返回自身且不重启。"""
        if self._server is not None:
            return self
        server = _Server((self._host, 0), _Handler)
        server.fake_remote = self
        self._server = server
        self._thread = threading.Thread(target=server.serve_forever, daemon=True)
        self._thread.start()
        return self

    def stop(self):
        """停止服务器并释放端口。"""
        if self._server is None:
            return
        self._server.shutdown()
        self._server.server_close()
        self._server = None
        self._thread = None

    def __enter__(self):
        return self.start()

    def __exit__(self, *exc):
        self.stop()

    @property
    def port(self):
        return self._server.server_port

    def url(self, path):
        """返回访问 ``path`` 的完整 URL（含随机端口）。"""
        if not path.startswith("/"):
            path = "/" + path
        return f"http://{self._host}:{self.port}{path}"

    def route(self, path, *, status=200, headers=None, body=b"", stream=None, hang=False):
        """注册 GET 路由构造响应。

        - ``body``: 一次性写入的字节；未显式给 Content-Length 时自动补齐。
        - ``stream``: 字节可迭代对象，逐块写入且不设 Content-Length
          （连接关闭定界），用于构造"流式实际超限"。
        - ``hang``: 接受连接后暂停 ``hang_pause`` 秒再断开且不返回响应头，
          用于构造"超时"。
        """
        self._routes[path] = {
            "status": status,
            "headers": dict(headers or {}),
            "body": body,
            "stream": stream,
            "hang": hang,
            "hang_pause": self._hang_pause,
        }
        return self
