# -*- coding: utf-8 -*-
"""
-------------------------------------------------
   File Name：     scdn.py
   Description :   SCDN代理源
   Author :        JHao
   date：          2026/5/31
-------------------------------------------------
   Change Activity:
                   2026/05/31:
                   2026/12/19: 解析表格协议徽标并增加 protocol=socks4/socks5 查询, 输出对应类型候选
-------------------------------------------------
"""
__author__ = 'JHao'

import re

from lxml import etree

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


class ScdnFetcher(BaseFetcher):
    """SCDN 代理接口 https://proxy.scdn.io/"""

    name = "scdn"
    enabled = True
    url = "https://proxy.scdn.io/"

    def fetch(self):
        tasks = [
            ("https://proxy.scdn.io/get_proxies.php?protocol=&country=&per_page=100&page=1",
             "http"),
            ("https://proxy.scdn.io/get_proxies.php?protocol=socks5&country=&per_page=100&page=1",
             "socks5"),
            ("https://proxy.scdn.io/get_proxies.php?protocol=socks4&country=&per_page=100&page=1",
             "socks4"),
        ]
        buckets = {"http": [], "socks5": [], "socks4": []}
        for url, default_type in tasks:
            try:
                r = WebRequest().get(url, timeout=5, retry_time=1, verify=False)
                self._parseResponse(r, default_type, buckets, default_type == "http")
            except Exception as e:
                logger.error("ProxyFetch - scdn: %s" % e)
        proxies = buckets["http"] + buckets["socks5"] + buckets["socks4"]
        for proxy in self.yieldUniqueProxies(proxies):
            yield proxy

    def _parseResponse(self, r, default_type, buckets, text_fallback):
        """解析单次响应, 表格协议徽标/数据字段优先, 无结构化数据时按需文本兜底"""
        data = r.json
        if not isinstance(data, dict):
            data = {}
        found = False
        table_html = data.get("table_html") or ""
        if table_html:
            tree = etree.HTML("<table>%s</table>" % table_html)
            for tr in tree.xpath("//tr"):
                cells = [" ".join(td.xpath(".//text()")).strip() for td in tr.xpath("./td")]
                if len(cells) >= 2:
                    ip_match = re.match(r'^\d{1,3}(?:\.\d{1,3}){3}$', cells[0])
                    port_match = re.match(r'^\d{2,5}$', cells[1])
                    if ip_match and port_match:
                        # 第 3 列为协议徽标(如 HTTP HTTPS SOCKS4 SOCKS5), 无该列时按请求类型兼容
                        protocol = cells[2] if len(cells) > 2 else ""
                        _appendCandidates(buckets, cells[0], cells[1], protocol, default_type)
                        found = True

        if not found:
            items = data.get("data", []) if isinstance(data.get("data"), list) else []
            for item in items:
                if not isinstance(item, dict):
                    continue
                ip = item.get("ip", "")
                port = item.get("port", "")
                if ip and port:
                    protocols = item.get("protocols", item.get("protocol", ""))
                    _appendCandidates(buckets, ip, port, protocols, default_type)
                    found = True

        if not found and text_fallback:
            _appendTextCandidates(buckets, r.text)


if __name__ == '__main__':
    for proxy in ScdnFetcher().fetch():
        print(proxy)
