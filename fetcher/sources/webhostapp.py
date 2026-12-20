# -*- coding: utf-8 -*-
"""
-------------------------------------------------
   File Name：     webhostapp.py
   Description :   WebHostApp代理源
   Author :        JHao
   date：          2026/11/21
-------------------------------------------------
   Change Activity:
                   2026/11/21: 新增 WebHostApp 代理源
                   2026/12/19: 保留 HTTP 采集; txt 无 socks 协议字段, 仅兼容行内 socks scheme
-------------------------------------------------
"""
__author__ = 'JHao'

import re

from fetcher.baseFetcher import BaseFetcher
from handler.logHandler import LogHandler
from util.webRequest import WebRequest

logger = LogHandler("fetcher")

_TEXT_PROXY_RE = re.compile(
    r'(?i)(?:(?<![a-z0-9])(socks4a?|sk4|socks5h?|sk5|https?)(?:://|[ \t]+))?'
    r'(?<![\d.])(\d{1,3}(?:\.\d{1,3}){3})(?:\s*:\s*|\s+)(\d{2,5})(?!\d)')


def _isValidProxy(ip, port):
    """校验 IPv4 与端口范围, 过滤文本中误匹配的数字"""
    try:
        octets = [int(part) for part in ip.split(".")]
        port = int(port)
    except (TypeError, ValueError):
        return False
    return (len(octets) == 4 and all(0 <= octet <= 255 for octet in octets)
            and 0 < port <= 65535)


def _formatProxy(host, port, proxy_type):
    host_port = "%s:%s" % (host, port)
    if proxy_type == "socks5":
        return "socks5://%s" % host_port
    if proxy_type == "socks4":
        return "socks4://%s" % host_port
    return host_port


def _parseTextProxies(text):
    """从纯文本提取 ip:port; 行内自带 socks4/socks5 scheme 时保留 scheme"""
    buckets = {"http": [], "socks5": [], "socks4": []}
    if not text:
        return []
    for match in _TEXT_PROXY_RE.finditer(text):
        scheme, ip, port = match.group(1), match.group(2), match.group(3)
        if not _isValidProxy(ip, port):
            continue
        host_port = "%s:%s" % (ip, port)
        scheme = (scheme or "").lower()
        if scheme.startswith("socks4") or scheme == "sk4":
            buckets["socks4"].append("socks4://%s" % host_port)
        elif scheme.startswith("socks5") or scheme == "sk5":
            buckets["socks5"].append("socks5://%s" % host_port)
        else:
            # 无 scheme 或显式 http/https 均按普通 HTTP 代理输出
            buckets["http"].append(host_port)
    return buckets["http"] + buckets["socks5"] + buckets["socks4"]


class WebHostAppFetcher(BaseFetcher):
    """WebHostApp https://jffjdjkbfek.000webhostapp.com/

    已核实该匿名免费空间只有 proxy.txt 纯文本 HTTP 列表(域名现已失效),
    无 socks 协议字段、查询参数或独立 socks 接口; 因此保留原有 HTTP
    采集, 仅在响应行内自带 socks4:// / socks5:// scheme 时保留 scheme。
    """

    name = "webhostapp"
    url = "https://jffjdjkbfek.000webhostapp.com/"

    # 域名已失效, 且来源可疑(匿名免费空间); 保留原有 HTTP 采集逻辑
    enabled = True

    api = "https://jffjdjkbfek.000webhostapp.com/proxy.txt"

    def fetch(self):
        try:
            r = WebRequest().get(self.api, timeout=10, retry_time=1)
            proxies = _parseTextProxies(r.text)
        except Exception as e:
            logger.error("ProxyFetch - webhostapp: %s" % e)
            return
        for proxy in self.yieldUniqueProxies(proxies):
            yield proxy


if __name__ == '__main__':
    for proxy in WebHostAppFetcher().fetch():
        print(proxy)
