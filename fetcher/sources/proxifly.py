# -*- coding: utf-8 -*-
"""
-------------------------------------------------
   File Name：     proxifly.py
   Description :   Proxifly代理源
   Author :        JHao
   date：          2026/06/01
-------------------------------------------------
   Change Activity:
                   2026/06/01:
                   2026/12/19: 按 protocol 字段同时采集 HTTP/SOCKS4/SOCKS5 候选, 兼容 proxy 自带 scheme
-------------------------------------------------
"""
__author__ = 'JHao'

import re

from fetcher.baseFetcher import BaseFetcher
from handler.logHandler import LogHandler
from util.webRequest import WebRequest

logger = LogHandler("fetcher")

_PROTOCOL_PRIORITY = ("http", "socks5", "socks4")


def _normalizeProtocols(value):
    """Proxifly 协议规范化: 仅接受 http(保持原有过滤), socks4/sk4/socks4a, socks5/sk5/socks5h"""
    if isinstance(value, (list, tuple, set)):
        text = " ".join(str(v) for v in value)
    else:
        text = str(value or "")
    tokens = re.findall(r'[a-z0-9]+', text.lower())
    found = set()
    for token in tokens:
        if token == "http":
            found.add("http")
        elif token in ("socks5", "sk5", "socks5h"):
            found.add("socks5")
        elif token in ("socks4", "sk4", "socks4a"):
            found.add("socks4")
    return [proxy_type for proxy_type in _PROTOCOL_PRIORITY if proxy_type in found]


def _formatProxy(host_port, proxy_type):
    if proxy_type == "socks5":
        return "socks5://%s" % host_port
    if proxy_type == "socks4":
        return "socks4://%s" % host_port
    return host_port


class ProxiFlyFetcher(BaseFetcher):
    """Proxifly https://proxifly.dev"""

    name = "proxifly"
    url = "https://proxifly.dev/"

    enabled = True  # 是否启用

    def fetch(self):
        r = WebRequest().get("https://cdn.jsdelivr.net/gh/proxifly/free-proxy-list@main/proxies/all/data.json", timeout=10)
        try:
            buckets = {"http": [], "socks5": [], "socks4": []}
            for each in r.json:
                if not isinstance(each, dict):
                    continue
                geolocation = each.get("geolocation")
                if not isinstance(geolocation, dict) or geolocation.get("country", "") != "CN":
                    continue
                proxy_value = each.get("proxy", "")
                if not proxy_value:
                    continue
                # protocol 字段优先(仅接受 http 与 socks, https 保持原有过滤);
                # 缺失时尝试从 proxy 的 scheme 推断
                protocol_types = _normalizeProtocols(each.get("protocol"))
                proxy_body = proxy_value
                if "://" in proxy_value:
                    scheme, proxy_body = proxy_value.split("://", 1)
                    if not protocol_types:
                        protocol_types = _normalizeProtocols(scheme)
                if not protocol_types:
                    continue
                # 用正则从 proxy 串提取 ip:port, 避免空列表 pop 异常
                host_ports = self.parseProxiesFromText(proxy_body)
                if not host_ports:
                    continue
                for host_port in host_ports:
                    for proxy_type in protocol_types:
                        buckets[proxy_type].append(_formatProxy(host_port, proxy_type))
            # 同一 ip:port 先 HTTP, 再 SOCKS5, 最后 SOCKS4(框架按先到先得入库)
            proxies = buckets["http"] + buckets["socks5"] + buckets["socks4"]
            for proxy in self.yieldUniqueProxies(proxies):
                yield proxy
        except Exception as e:
            logger.error("ProxyFetch - proxifly: %s" % e)


if __name__ == '__main__':
    for proxy in ProxiFlyFetcher().fetch():
        print(proxy)
