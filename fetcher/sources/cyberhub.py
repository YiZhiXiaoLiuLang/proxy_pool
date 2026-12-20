# -*- coding: utf-8 -*-
"""
-------------------------------------------------
   File Name：     cyberhub.py
   Description :   CyberHub代理源
   Author :        JHao
   date：          2026/11/21
-------------------------------------------------
   Change Activity:
                   2026/11/21: 新增 CyberHub 代理源
                   2026/12/19: 保留 http.txt HTTP 采集; 历史 socks.txt 已停放无可用数据, 仅兼容行内 socks scheme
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


class CyberHubFetcher(BaseFetcher):
    """CyberHub https://cyber-hub.net/

    已核实历史记录: 站点曾提供 /proxy/http.txt 与 /proxy/socks.txt 两个
    路径, 但 Wayback/Common Crawl 中两者均为停放页/网关页, 没有可解析的
    socks 数据或协议字段; 当前 http.txt 也已变成停放域名跳转页。因此保留
    原有 HTTP 采集, 不臆造 socks4/socks5 接口; 若响应行内自带 socks scheme
    则按 scheme 输出。
    """

    name = "cyberhub"
    url = "https://cyber-hub.net/"

    # 实测已变成停放域名跳转页, 无代理数据; 保留原有 HTTP 采集逻辑
    enabled = True

    api = "https://cyber-hub.net/proxy/http.txt"

    def fetch(self):
        try:
            r = WebRequest().get(self.api, timeout=10, retry_time=1)
            proxies = _parseTextProxies(r.text)
        except Exception as e:
            logger.error("ProxyFetch - cyberhub: %s" % e)
            return
        for proxy in self.yieldUniqueProxies(proxies):
            yield proxy


if __name__ == '__main__':
    for proxy in CyberHubFetcher().fetch():
        print(proxy)
