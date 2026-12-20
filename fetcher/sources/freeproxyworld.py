# -*- coding: utf-8 -*-
"""
-------------------------------------------------
   File Name：     freeproxyworld.py
   Description :   FreeProxyWorld代理源
   Author :        JHao
   date：          2026/11/21
-------------------------------------------------
   Change Activity:
                   2026/11/21: 新增 freeproxyworld 代理源
                   2026/12/19: 按 type 查询参数与协议徽标采集 socks4/socks5 代理
-------------------------------------------------
"""
__author__ = 'JHao'

import re
from time import sleep

from fetcher.baseFetcher import BaseFetcher
from handler.logHandler import LogHandler
from util.webRequest import WebRequest

logger = LogHandler("fetcher")

_IP_RE = re.compile(r'^\d{1,3}(?:\.\d{1,3}){3}$')
_PORT_RE = re.compile(r'^\d{2,5}$')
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
        elif token == "sk5" or token.startswith("socks5"):
            found.add("socks5")
        elif token == "sk4" or token.startswith("socks4"):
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
    """按类型分桶收集: 同一 ip:port 先 HTTP 后 SOCKS5 再 SOCKS4"""
    for proxy_type in _normalizeProtocols(protocols, default):
        buckets[proxy_type].append(_formatProxy(host, port, proxy_type))


class FreeProxyWorldFetcher(BaseFetcher):
    """FreeProxyWorld https://www.freeproxy.world/ (实测可用)

    实测页面存在 type=http/https/socks4/socks5 筛选参数, 表格协议列可包含
    多个徽标(如 http socks4 socks5)。默认列表先按 page 抓取, 再各抓一页
    type=socks5 / type=socks4 补充 socks 候选; 多协议同一 ip:port 按
    HTTP -> SOCKS5 -> SOCKS4 排序输出, 框架先去先得时优先保留 HTTP。
    """

    name = "freeproxyworld"
    url = "https://www.freeproxy.world/"
    enabled = True
    request_interval = 2
    socks_page_count = 1

    @staticmethod
    def _buildUrl(proxy_type, page):
        return ("https://www.freeproxy.world/?type=%s&anonymity=&country="
                "&speed=&port=&page=%d" % (proxy_type or "", page))

    def fetch(self, page_count=5, socks_page_count=None):
        if socks_page_count is None:
            socks_page_count = self.socks_page_count
        tasks = []
        for page in range(1, page_count + 1):
            tasks.append(("", "http", page))
        for page in range(1, socks_page_count + 1):
            tasks.append(("socks5", "socks5", page))
            tasks.append(("socks4", "socks4", page))

        buckets = {"http": [], "socks5": [], "socks4": []}
        for type_param, default_type, page in tasks:
            url = self._buildUrl(type_param, page)
            try:
                r = WebRequest().get(url, timeout=10, retry_time=1)
                tree = r.tree
                if tree is not None:
                    for tr in tree.xpath("//table//tr"):
                        ip = "".join(tr.xpath("./td[1]/text()")).strip()
                        port = "".join(tr.xpath("./td[2]/a/text()")).strip()
                        if not port:
                            port = "".join(tr.xpath("./td[2]//text()")).strip()
                        if not _IP_RE.match(ip) or not _PORT_RE.match(port):
                            continue
                        # 第 6 列可能包含 http/https/socks4/socks5 多个协议徽标
                        protocols = " ".join(tr.xpath("./td[6]//text()")).strip()
                        _appendCandidates(buckets, ip, port, protocols, default_type)
            except Exception as e:
                logger.error("ProxyFetch - %s: %s" % (self.name, e))
            sleep(self.request_interval)

        proxies = buckets["http"] + buckets["socks5"] + buckets["socks4"]
        for proxy in self.yieldUniqueProxies(proxies):
            yield proxy


if __name__ == '__main__':
    for proxy in FreeProxyWorldFetcher().fetch():
        print(proxy)
