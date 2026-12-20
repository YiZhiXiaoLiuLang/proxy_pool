# -*- coding: utf-8 -*-
"""
-------------------------------------------------
   File Name：     freevpnnode.py
   Description :   FreeVPNNode代理源
   Author :        JHao
   date：          2026/5/31
-------------------------------------------------
   Change Activity:
                   2026/05/31:
                   2026/12/19: 按表格协议列识别 HTTP/SOCKS4/SOCKS5, 输出对应类型候选
-------------------------------------------------
"""
__author__ = 'JHao'

import re

from fetcher.baseFetcher import BaseFetcher
from util.webRequest import WebRequest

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
    """文本兜底: 解析 ip:port, 行内带 socks scheme 时保留 scheme, skip_keys 跳过表格已解析代理"""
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


class FreeVPNNodeFetcher(BaseFetcher):
    """FreeVPNNode https://cn.freevpnnode.com"""

    name = "freevpnnode"
    url = "https://cn.freevpnnode.com"

    def fetch(self):
        url = "https://cn.freevpnnode.com/free-proxy/"
        r = WebRequest().get(url, timeout=5, retry_time=1, verify=False)
        buckets = {"http": [], "socks5": [], "socks4": []}
        table_keys = set()
        if r.tree is not None:
            for tr in r.tree.xpath("//tr"):
                cells = [" ".join(td.xpath(".//text()")).strip() for td in tr.xpath("./td")]
                if len(cells) >= 2:
                    ip_match = re.match(r'^\d{1,3}(?:\.\d{1,3}){3}$', cells[0])
                    port_match = re.match(r'^\d{2,5}$', cells[1])
                    if ip_match and port_match:
                        table_keys.add("%s:%s" % (cells[0], cells[1]))
                        # 表格第 6 列为协议(HTTP/HTTPS/SOCKS4/SOCKS5), 无该列时按 HTTP 兼容
                        protocol = cells[5] if len(cells) > 5 else ""
                        _appendCandidates(buckets, cells[0], cells[1], protocol, "http")
        # 文本兜底只补充表格未覆盖的代理, 避免把表格中的 socks 行再次当作 HTTP
        _appendTextCandidates(buckets, r.text, table_keys)
        proxies = buckets["http"] + buckets["socks5"] + buckets["socks4"]
        for proxy in self.yieldUniqueProxies(proxies):
            yield proxy


if __name__ == '__main__':
    for proxy in FreeVPNNodeFetcher().fetch():
        print(proxy)
