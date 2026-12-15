import json
import logging
import re
import socket

from mitmproxy import ctx, http, tls

ip = "127.0.0.1"
port = 21000
rd_res = False
# 这两个字段是主机告诉客机「gate / 日志往哪连」，必须换成客机实际能到达的主机地址
GATE_KEYS = ("gate_tcp_ip", "client_log_tcp_ip")

logger = logging.getLogger(__name__)


class Redirector:
    @staticmethod
    def _host_pattern() -> str:
        resource_exclusion = (
            "" if rd_res else r"(?!cdn-of\.inutan\.com\.?(?::\d+)?$)"
        )
        return rf"^{resource_exclusion}(?:[^.:]+\.)+inutan\.com\.?(?::\d+)?$"

    def load(self, loader) -> None:
        # 在协议识别时放行其他连接，避免先替换 HTTPS 证书再到 request 中放行。
        ctx.options.update(allow_hosts=[self._host_pattern()])

    def tls_clienthello(self, data: tls.ClientHelloData) -> None:
        # 请求将转发到 HTTP 私服，不需要先与官方服务器完成 TLS 握手。
        if data.client_hello.sni and re.fullmatch(
            self._host_pattern(), data.client_hello.sni, re.IGNORECASE
        ):
            data.establish_server_tls_first = False

    def request(self, flow: http.HTTPFlow) -> None:
        full_host = flow.request.pretty_host
        if not re.fullmatch(self._host_pattern(), full_host, re.IGNORECASE):
            return

        self._redirect(flow, orig_host=full_host)
        logger.info("重定向 %s → %s:%s", full_host, ip, port)

    def response(self, flow: http.HTTPFlow) -> None:
        url = flow.request.pretty_url
        if "inutan.com" not in (flow.request.host_header or "") and "127.0.0.1" not in url:
            return
        body = flow.response.get_text(strict=False) or ""
        fixed = self._fix_gate(body, flow)
        if fixed != body:
            flow.response.set_text(fixed)
            body = fixed
        logger.info(
            "RESP %s %s -> %s | %s",
            flow.request.method,
            url[:120],
            flow.response.status_code,
            body[:300].replace("\n", " "),
        )

    @staticmethod
    def _local_ip_for(peer: str) -> str:
        """本机面对这个客机的那张网卡的地址：局域网客机拿到局域网 IP，Radmin 客机拿到 26.x。"""
        if not peer:
            return ""
        s = None
        try:
            s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            s.settimeout(0.5)
            s.connect((peer, 9))
            return s.getsockname()[0]
        except Exception:
            return ""
        finally:
            if s is not None:
                s.close()

    def _fix_gate(self, body: str, flow: http.HTTPFlow) -> str:
        if not any(('"%s"' % k) in body for k in GATE_KEYS):
            return body
        try:
            data = json.loads(body)
        except Exception:
            return body
        if not isinstance(data, dict):
            return body
        try:
            peer = (flow.client_conn.peername or ("", 0))[0] or ""
        except Exception:
            peer = ""
        local = self._local_ip_for(peer)
        if not local:
            return body
        changed = [k for k in GATE_KEYS if k in data and data[k] != local]
        if not changed:
            return body
        for k in changed:
            data[k] = local
        logger.info("gate 地址按客机 %s 改写为 %s（%s）", peer, local, ",".join(changed))
        return json.dumps(data, ensure_ascii=False)

    def _redirect(self, flow: http.HTTPFlow, orig_host: str) -> None:
        original_host_header = flow.request.host_header or orig_host
        flow.request.scheme = "http"
        flow.request.host = ip
        flow.request.port = port
        flow.request.host_header = original_host_header


addons = [Redirector()]
