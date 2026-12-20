# -*- coding: utf-8 -*-
"""
-------------------------------------------------
   File Name：     roundproxies.py
   Description :   Roundproxies
   Author :        JHao
   date：          2026/06/09
-------------------------------------------------
   Change Activity:
                   2026/06/09:
                   2026/12/19: 按 protocols 字段与 protocols=socks4/socks5 查询支持 SOCKS 候选
-------------------------------------------------
"""
__author__ = 'JHao'

import re

from fetcher.baseFetcher import BaseFetcher
from handler.logHandler import LogHandler
from util.webRequest import WebRequest

logger = LogHandler("fetcher")

_PROTOCOL_PRIORITY = ("http", "socks5", "socks4")


def _normalizeProtocols(value, default=""):
    """解析协议字段(字符串/列表), 返回按 http > socks5 > socks4 排序的类型列表"""
    if isinstance(value, (list, tuple, set)):
        text = " ".join(str(v) for v in value)
    else:
        text = str(value or "")
    tokens = re.findall(r'[a-z0-9]+', text.lower())
    found = set()
    for token in tokens:
        if token in ("http", "https"):
            found.add("http")
        elif token in ("socks5", "sk5", "socks5h"):
            found.add("socks5")
        elif token in ("socks4", "sk4", "socks4a"):
            found.add("socks4")
    if not found and default:
        found.add(default)
    return [proxy_type for proxy_type in _PROTOCOL_PRIORITY if proxy_type in found]


def _formatProxy(host, port, proxy_type):
    host_port = "%s:%s" % (host, port)
    if proxy_type == "socks5":
        return "socks5://%s" % host_port
    if proxy_type == "socks4":
        return "socks4://%s" % host_port
    return host_port


def _appendCandidates(buckets, host, port, protocols, default=""):
    """按类型分桶收集候选: 同一 ip:port 先 HTTP 后 SOCKS5 再 SOCKS4"""
    for proxy_type in _normalizeProtocols(protocols, default):
        buckets[proxy_type].append(_formatProxy(host, port, proxy_type))


class RoundProxiesFetcher(BaseFetcher):
    """Roundproxies https://roundproxies.com/free-proxy-list"""

    name = "roundproxies"
    url = "https://roundproxies.com/free-proxy-list"

    enabled = True

    def fetch(self):
        page_size = 50
        base_url = ("https://roundproxies.com/api/get-free-proxies/"
                    "?limit=%d&page=1&sort_by=lastChecked&sort_type=desc" % page_size)
        tasks = [
            (base_url, "http"),
            (base_url + "&protocols=socks5", "socks5"),
            (base_url + "&protocols=socks4", "socks4"),
        ]
        buckets = {"http": [], "socks5": [], "socks4": []}
        for url, default_type in tasks:
            try:
                r = WebRequest().get(url, timeout=10)
                payload = r.json
                data = payload.get("data", []) if isinstance(payload, dict) else []
                for each in data:
                    if not isinstance(each, dict):
                        continue
                    ip = each.get("ip", "")
                    port = each.get("port", "")
                    if ip and port:
                        protocols = each.get("protocols", each.get("protocol", ""))
                        _appendCandidates(buckets, ip, port, protocols, default_type)
            except Exception as e:
                logger.error("ProxyFetch - roundproxies: %s" % e)
        proxies = buckets["http"] + buckets["socks5"] + buckets["socks4"]
        for proxy in self.yieldUniqueProxies(proxies):
            yield proxy


if __name__ == '__main__':
    for proxy in RoundProxiesFetcher().fetch():
        print(proxy)
