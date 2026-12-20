# -*- coding: utf-8 -*-
"""
-------------------------------------------------
   File Name：     spysone.py
   Description :   Spys.one代理源
   Author :        JHao
   date：          2026/11/21
-------------------------------------------------
   Change Activity:
                   2026/11/21: 新增 Spys.one 代理源
                   2026/12/19: 增加 socks-proxy-list 页面采集, 按 Proxy type 列输出 socks scheme
-------------------------------------------------
"""
__author__ = 'JHao'

import html
import re
from time import sleep

from fetcher.baseFetcher import BaseFetcher
from handler.logHandler import LogHandler
from util.webRequest import WebRequest

logger = LogHandler("fetcher")

IP_PORT_PATTERN = re.compile(r'^\d{1,3}(?:\.\d{1,3}){3}:\d{2,5}$')
_IP_RE = re.compile(r'(?<![\d.])(\d{1,3}(?:\.\d{1,3}){3})(?![\d.])')
_PORT_RE = re.compile(r'^\d{2,5}$')

TABLE_PROXY_PATTERN = re.compile(
    r'<td.*?>[\s\S]*?(\d{1,3}(?:\.\d{1,3}){3})[\s\S]*?</td>[\s\S]*?'
    r'<td.*?>[\s\S]*?(\d{2,5})[\s\S]*?</td>')

_PROTOCOL_PRIORITY = ("http", "socks5", "socks4")

_TEXT_PROXY_RE = re.compile(
    r'(?i)(?:(?<![a-z0-9])(socks4a?|sk4|socks5h?|sk5|https?)://)?'
    r'(?<![\d.])(\d{1,3}(?:\.\d{1,3}){3})(?:\s*:\s*|\s+)(\d{2,5})(?!\d)')

_ROW_PATTERN = re.compile(r'<tr\b[^>]*>([\s\S]*?)</tr>', re.I)
_CELL_PATTERN = re.compile(r'<t[dh]\b[^>]*>([\s\S]*?)</t[dh]>', re.I)
_PROTOCOL_TOKEN_RE = re.compile(
    r'(?i)(?:socks[\s._-]*[45][a-z]?|sk[45]|https?)\b')


def _is_valid_proxy(proxy):
    """校验 ip:port 字符串格式及端口范围"""
    if not IP_PORT_PATTERN.match(proxy):
        return False
    return 0 < int(proxy.rsplit(':', 1)[1]) < 65536


def _normalizeProtocols(value, default=""):
    """解析协议字段(字符串/列表), 返回按 http > socks5 > socks4 排序的类型列表"""
    if isinstance(value, (list, tuple, set)):
        text = " ".join(str(v) for v in value)
    else:
        text = str(value or "")
    text = re.sub(r'(?i)(socks)[\s._-]*([45])', r'\1\2', text)
    tokens = re.findall(r'[a-z0-9]+', text.lower())
    found = set()
    for token in tokens:
        if token in ("http", "https"):
            found.add("http")
        elif token in ("socks5", "sk5") or token.startswith("socks5"):
            found.add("socks5")
        elif token in ("socks4", "sk4") or token.startswith("socks4"):
            found.add("socks4")
    if not found and default:
        found.update(_normalizeProtocols(default))
    return [proxy_type for proxy_type in _PROTOCOL_PRIORITY if proxy_type in found]


def _formatProxy(host, port, proxy_type):
    host_port = "%s:%s" % (host, port)
    if proxy_type == "socks5":
        return "socks5://%s" % host_port
    if proxy_type == "socks4":
        return "socks4://%s" % host_port
    return host_port


def _appendCandidates(buckets, host, port, protocols, default="http"):
    """按类型分桶收集: 同一 ip:port 先 HTTP 后 SOCKS5 再 SOCKS4"""
    for proxy_type in _normalizeProtocols(protocols, default):
        buckets[proxy_type].append(_formatProxy(host, port, proxy_type))


def _appendRowCandidates(row_html, buckets, default_type="http"):
    """解析一行表格: 定位 ip:port, 读取 Proxy type 列(兼容 sk4/sk5/socks4a/socks5h)"""
    cells = []
    for cell in _CELL_PATTERN.findall(row_html):
        # 去掉 script(端口可能被 JS 加密)与标签, 保留可见文本
        plain = re.sub(r'<script\b[^>]*>[\s\S]*?</script>', ' ', cell,
                       flags=re.I)
        plain = html.unescape(re.sub(r'<[^>]+>', ' ', plain))
        cells.append(re.sub(r'\s+', ' ', plain).strip())
    if not cells:
        return False
    ip = port = None
    for cell in cells:
        # 兼容 ip:port 同单元格、ip 与 port 分列
        match = _TEXT_PROXY_RE.search(cell)
        if match and _is_valid_proxy("%s:%s" % (match.group(2), match.group(3))):
            ip, port = match.group(2), match.group(3)
            break
    if ip is None:
        for cell in cells:
            match = _IP_RE.search(cell)
            if match:
                ip = match.group(1)
                break
        if ip is None:
            return False
        for cell in cells:
            if _PORT_RE.match(cell) and 0 < int(cell) < 65536:
                port = cell
                break
    if ip is None or port is None:
        return False
    if not _is_valid_proxy("%s:%s" % (ip, port)):
        return False
    protocol_parts = []
    for cell in cells:
        if _PROTOCOL_TOKEN_RE.search(cell):
            protocol_parts.append(cell)
    before = sum(len(v) for v in buckets.values())
    _appendCandidates(
        buckets, ip, port, " ".join(protocol_parts), default_type)
    return sum(len(v) for v in buckets.values()) > before


def _appendTextCandidates(buckets, text, default_type="http"):
    """文本兜底: 解析 ip:port, 行内 scheme 优先, 否则使用默认类型"""
    if not text:
        return
    plain = html.unescape(text)
    for match in _TEXT_PROXY_RE.finditer(plain):
        ip, port = match.group(2), match.group(3)
        if not _is_valid_proxy("%s:%s" % (ip, port)):
            continue
        scheme = (match.group(1) or "").lower()
        protocols = _normalizeProtocols(scheme) if scheme else []
        if not protocols:
            protocols = _normalizeProtocols("", default_type or "http")
        for proxy_type in protocols:
            buckets[proxy_type].append(_formatProxy(ip, port, proxy_type))


class SpysOneFetcher(BaseFetcher):
    """Spys.one http://spys.one/en/http-proxy-list/（连接超时，默认禁用）

    归档核实(2017): 站点有独立 /en/socks-proxy-list/ 页面, 表格含
    "Proxy type"列(SOCKS4/SOCKS5), 故新增该页面请求并按类型列区分;
    原 HTTP/HTTPS 页面类型列只有 HTTP/HTTPS。socks 请求失败不影响 HTTP 结果。
    """

    name = "spysone"
    url = "http://spys.one/en/http-proxy-list/"
    enabled = True

    # 采集顺序: HTTP -> HTTPS -> SOCKS5(独立 socks 页面, 类型列可覆盖);
    # 同一 ip:port 输出顺序为 HTTP > SOCKS5 > SOCKS4。
    urls = [
        (None, "http://spys.one/en/http-proxy-list/"),
        (None, "http://spys.one/en/https-ssl-proxy"),
        ("socks5", "http://spys.one/en/socks-proxy-list/"),
    ]

    def fetch(self):
        buckets = {"http": [], "socks5": [], "socks4": []}
        for index, (default_type, url) in enumerate(self.urls):
            try:
                r = WebRequest().get(url, timeout=10, retry_time=1)
                text = r.text or ""
                found = False
                for row in _ROW_PATTERN.findall(text):
                    if _appendRowCandidates(
                            row, buckets, default_type or "http"):
                        found = True
                if not found:
                    # 兼容简化/无 tr 的响应, 保持原正则兜底
                    for ip, port in TABLE_PROXY_PATTERN.findall(text):
                        proxy = "%s:%s" % (ip, port)
                        if _is_valid_proxy(proxy):
                            _appendCandidates(
                                buckets, ip, port, "",
                                default_type or "http")
                            found = True
                if not found:
                    _appendTextCandidates(
                        buckets, text, default_type or "http")
            except Exception as e:
                # 单个页面失败不影响其它页面(包括 socks 失败保留 HTTP 结果)
                logger.error("ProxyFetch - spysone: %s" % e)
            if index < len(self.urls) - 1:
                sleep(2)  # 页面之间限速
        proxies = buckets["http"] + buckets["socks5"] + buckets["socks4"]
        for proxy in self.yieldUniqueProxies(proxies):
            yield proxy


if __name__ == '__main__':
    for proxy in SpysOneFetcher().fetch():
        print(proxy)
