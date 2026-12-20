# -*- coding: utf-8 -*-
"""
-------------------------------------------------
   File Name：     goodips.py
   Description :   谷德代理代理源
   Author :        JHao
   date：          2026/5/31
-------------------------------------------------
   Change Activity:
                   2026/05/31:
                   2026/12/19: 按协议列与 protocol=Socks4/Socks5 查询识别 HTTP/SOCKS 候选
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


class GoodipsFetcher(BaseFetcher):
    """谷德代理 https://www.goodips.com/"""

    name = "goodips"
    url = "https://www.goodips.com/"

    def fetch(self):
        # 首页表格协议列区分 HTTP/HTTPS/Socks4/Socks5, 并支持 ?protocol=Socks4/Socks5 过滤
        tasks = [
            ("https://www.goodips.com/", "http"),
            ("https://www.goodips.com/?protocol=Socks5", "socks5"),
            ("https://www.goodips.com/?protocol=Socks4", "socks4"),
        ]
        buckets = {"http": [], "socks5": [], "socks4": []}
        for url, default_type in tasks:
            try:
                tree = WebRequest().get(url, verify=False).tree
                if tree is None:
                    continue
                for item in tree.xpath("//div[@class='table-list']"):
                    ip = "".join(item.xpath("./ul/li[1]/text()")).strip()
                    port = "".join(item.xpath("./ul/li[2]/text()")).strip()
                    # 第 5 列为协议(HTTP/HTTPS/Socks4/Socks5)
                    protocol = "".join(item.xpath("./ul/li[5]/text()")).strip()
                    if ip and port:
                        _appendCandidates(buckets, ip, port, protocol, default_type)
            except Exception as e:
                logger.error("ProxyFetch - goodips: %s" % e)
        proxies = buckets["http"] + buckets["socks5"] + buckets["socks4"]
        for proxy in self.yieldUniqueProxies(proxies):
            yield proxy


if __name__ == '__main__':
    for proxy in GoodipsFetcher().fetch():
        print(proxy)
