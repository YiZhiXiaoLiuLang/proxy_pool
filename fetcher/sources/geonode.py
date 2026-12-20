# -*- coding: utf-8 -*-
"""
-------------------------------------------------
   File Name：     geonode.py
   Description :   Geonode代理源
   Author :        JHao
   date：          2026/5/31
-------------------------------------------------
   Change Activity:
                   2026/05/31:
                   2026/12/19: 支持 protocols 字段与 protocols=socks4,socks5 查询, 按协议输出候选
-------------------------------------------------
"""
__author__ = 'JHao'

import re

from fetcher.baseFetcher import BaseFetcher
from handler.logHandler import LogHandler
from util.webRequest import WebRequest

logger = LogHandler("fetcher")

_PROTOCOL_PRIORITY = ("http", "socks5", "socks4")

_TEXT_PROXY_RE = re.compile(
    r'(?i)(?:(?<![a-z0-9])(socks4a?|sk4|socks5h?|sk5)://)?'
    r'(?<![\d.])(\d{1,3}(?:\.\d{1,3}){3})(?:\s*:\s*|\s+)(\d{2,5})(?!\d)')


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


def _appendTextCandidates(buckets, text, skip_keys=None):
    """文本兜底: 解析 ip:port, 行内带 socks scheme 时保留 scheme, skip_keys 跳过已解析代理"""
    if not text:
        return
    for scheme, ip, port in _TEXT_PROXY_RE.findall(text):
        host_port = "%s:%s" % (ip, port)
        if skip_keys and host_port in skip_keys:
            continue
        scheme = scheme.lower()
        if scheme.startswith("socks4") or scheme == "sk4":
            buckets["socks4"].append("socks4://%s" % host_port)
        elif scheme.startswith("socks5") or scheme == "sk5":
            buckets["socks5"].append("socks5://%s" % host_port)
        else:
            buckets["http"].append(host_port)


class GeonodeFetcher(BaseFetcher):
    """Geonode Free Proxy https://geonode.com/"""

    name = "geonode"
    url = "https://geonode.com/"

    def fetch(self):
        base_url = "https://proxylist.geonode.com/api/proxy-list?"
        tasks = [
            # 保留原有 HTTP 请求, 响应条目仍按 protocols 字段分类(可能混有 socks)
            (base_url + "filterLastChecked=10&page=1&limit=100&sort_by=lastChecked&sort_type=desc",
             "http", True),
            # protocols 参数支持 socks4/socks5, 单独抓取 socks 代理
            (base_url + "protocols=socks4,socks5&page=1&limit=100&sort_by=lastChecked&sort_type=desc",
             "", False),
        ]
        buckets = {"http": [], "socks5": [], "socks4": []}
        for url, default_type, text_fallback in tasks:
            try:
                r = WebRequest().get(url, timeout=5, retry_time=1, verify=False)
                payload = r.json
                data = payload.get("data", []) if isinstance(payload, dict) else []
                before = sum(len(v) for v in buckets.values())
                for item in data:
                    if not isinstance(item, dict):
                        continue
                    ip = item.get("ip", "")
                    port = item.get("port", "")
                    if ip and port:
                        _appendCandidates(buckets, ip, port, item.get("protocols", ""), default_type)
                if text_fallback and sum(len(v) for v in buckets.values()) == before:
                    _appendTextCandidates(buckets, r.text)
            except Exception as e:
                logger.error("ProxyFetch - geonode: %s" % e)
        proxies = buckets["http"] + buckets["socks5"] + buckets["socks4"]
        for proxy in self.yieldUniqueProxies(proxies):
            yield proxy


if __name__ == '__main__':
    for proxy in GeonodeFetcher().fetch():
        print(proxy)
