# -*- coding: utf-8 -*-
"""
-------------------------------------------------
   File Name：     usproxy.py
   Description :   USProxy代理源
   Author :        JHao
   date：          2026/11/21
-------------------------------------------------
   Change Activity:
                   2026/11/21: 新增 usproxy 代理源
                   2026/12/19: 按表格 Protocol 列识别 socks4/socks5 并兼容新版 fpl-ip 行结构
-------------------------------------------------
"""
__author__ = 'JHao'

import re

from fetcher.baseFetcher import BaseFetcher
from handler.logHandler import LogHandler
from util.webRequest import WebRequest

logger = LogHandler("fetcher")

_ROW_RE = re.compile(
    r'<td[^>]*>\s*(\d{1,3}(?:\.\d{1,3}){3})\s*</td>\s*'
    r'<td[^>]*>\s*(\d{2,5})\s*</td>')
_IP_PORT_RE = re.compile(r'^(\d{1,3}(?:\.\d{1,3}){3}):(\d{2,5})$')
_IP_RE = re.compile(r'^\d{1,3}(?:\.\d{1,3}){3}$')
_PORT_RE = re.compile(r'^\d{2,5}$')
_TR_RE = re.compile(r'<tr[^>]*>([\s\S]*?)</tr>', re.I)
_CELL_RE = re.compile(r'<t[dh][^>]*>([\s\S]*?)</t[dh]>', re.I)
_TAG_RE = re.compile(r'<[^>]+>')
_CELL_IP_PORT_RE = re.compile(
    r'(\d{1,3}(?:\.\d{1,3}){3})\s*:\s*(\d{2,5})')
_PROTOCOL_PRIORITY = ("http", "socks5", "socks4")
_TEXT_PROXY_RE = re.compile(
    r'(?i)(?:(?<![a-z0-9])(socks4a?|sk4|socks5h?|sk5)://)?'
    r'(?<![\d.])(\d{1,3}(?:\.\d{1,3}){3})(?:\s*:\s*|\s+)(\d{2,5})(?!\d)')


def _normalizeProtocols(value, default=""):
    """解析协议字段, 返回按 http > socks5 > socks4 排序的类型列表"""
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


def _appendTextCandidates(buckets, text):
    """文本兜底: 解析 ip:port, 行内带 socks scheme 时保留 scheme"""
    if not text:
        return
    for scheme, ip, port in _TEXT_PROXY_RE.findall(text):
        host_port = "%s:%s" % (ip, port)
        scheme = (scheme or "").lower()
        if scheme.startswith("socks4") or scheme == "sk4":
            buckets["socks4"].append("socks4://%s" % host_port)
        elif scheme.startswith("socks5") or scheme == "sk5":
            buckets["socks5"].append("socks5://%s" % host_port)
        else:
            buckets["http"].append(host_port)


def _cellText(fragment):
    """去掉 td 内标签并压缩空白"""
    return " ".join(_TAG_RE.sub('', fragment or '').split()).strip()


def _parseRow(row_html):
    """解析一行, 返回 (ip, port, protocol) 或 None

    新版: td[0] 含 ip:port(端口在 span 内), td[1] 为 Protocol;
    旧版: td[0] 为 ip, td[1] 为 port, td[2] 可能为协议/国家。
    """
    cells = [_cellText(cell) for cell in _CELL_RE.findall(row_html or '')]
    if len(cells) < 2:
        return None
    match = _CELL_IP_PORT_RE.search(cells[0])
    if match and _IP_PORT_RE.match("%s:%s" % (match.group(1), match.group(2))):
        return match.group(1), match.group(2), cells[1]
    if _IP_RE.match(cells[0]) and _PORT_RE.match(cells[1]):
        protocol = cells[2] if len(cells) > 2 else ""
        return cells[0], cells[1], protocol
    return None


class UsProxyFetcher(BaseFetcher):
    """
    US Proxy https://www.us-proxy.org/

    实测结论: 站点可返回 200, 新版主表行 td[0] 形如
    ip + <span class=fpl-port>:port</span>, td[1] 为 Protocol 列,
    混有 HTTP 与 SOCKS4(也兼容 SOCKS5 及 sk4/sk5/socks4a/socks5h);
    站点无独立 socks 列表页(socks5-proxies.html 返回同页), 故只解析
    主表 Protocol 列, 不额外请求 socks 页面。
    """

    name = "usproxy"
    url = "https://www.us-proxy.org/"
    enabled = True

    def fetch(self):
        try:
            r = WebRequest().get(self.url, timeout=10, retry_time=1)
            text = r.text or ''
            buckets = {"http": [], "socks5": [], "socks4": []}
            found = False

            for row_html in _TR_RE.findall(text):
                parsed = _parseRow(row_html)
                if not parsed:
                    continue
                ip, port, protocol = parsed
                _appendCandidates(buckets, ip, port, protocol, "http")
                found = True

            # 兜底 1: 无 <tr> 片段时按旧版相邻 td 正则提取
            if not found:
                for ip, port in _ROW_RE.findall(text):
                    if _IP_PORT_RE.match("%s:%s" % (ip, port)):
                        _appendCandidates(buckets, ip, port, "", "http")
                        found = True

            # 兜底 2: 纯文本 ip:port, 保留行内 socks scheme
            if not found:
                _appendTextCandidates(buckets, text)

            proxies = buckets["http"] + buckets["socks5"] + buckets["socks4"]
            for proxy in self.yieldUniqueProxies(proxies):
                yield proxy
        except Exception as e:
            logger.error("ProxyFetch - %s: %s" % (self.name, e))


if __name__ == '__main__':
    for proxy in UsProxyFetcher().fetch():
        print(proxy)
