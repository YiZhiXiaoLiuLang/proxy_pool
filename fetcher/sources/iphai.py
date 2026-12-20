# -*- coding: utf-8 -*-
"""
-------------------------------------------------
   File Name：     iphai.py
   Description :   IP海代理源
   Author :        JHao
   date：          2026/11/21
-------------------------------------------------
   Change Activity:
                   2026/11/21: 新增 IP海 代理源
                   2026/12/19: 解析类型列中的 socks scheme 并保留文本 scheme; 免费页无 socks 列表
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
_IP_RE = re.compile(r'\b(\d{1,3}(?:\.\d{1,3}){3})\b')
_PORT_RE = re.compile(r'^\d{2,5}$')

TABLE_PROXY_PATTERN = re.compile(
    r'<td>\s*?(\d{1,3}(?:\.\d{1,3}){3})\s*?</td>[\s\S]*?'
    r'<td>\s*?(\d{2,5})\s*?</td>')

_PROTOCOL_PRIORITY = ("http", "socks5", "socks4")

_TEXT_PROXY_RE = re.compile(
    r'(?i)(?:(?<![a-z0-9])(socks4a?|sk4|socks5h?|sk5|https?)://)?'
    r'(?<![\d.])(\d{1,3}(?:\.\d{1,3}){3})(?:\s*:\s*|\s+)(\d{2,5})(?!\d)')

_ROW_PATTERN = re.compile(r'<tr\b[^>]*>([\s\S]*?)</tr>', re.I)
_CELL_PATTERN = re.compile(r'<t[dh]\b[^>]*>([\s\S]*?)</t[dh]>', re.I)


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


def _appendRowCells(cells, buckets):
    """解析一行单元格, 定位 ip/port 并根据其余单元格(类型列)决定协议"""
    cells = [cell.strip() for cell in cells if cell and cell.strip()]
    ip = port = None
    used = set()
    for index, cell in enumerate(cells):
        match = _IP_RE.search(cell)
        if not match:
            continue
        # 端口通常在 IP 后一个单元格, 也兼容 IP:Port 同单元格
        host_port_match = re.search(
            r'(?<![\d.])(\d{1,3}(?:\.\d{1,3}){3}):(\d{2,5})(?!\d)', cell)
        if host_port_match:
            ip, port = host_port_match.group(1), host_port_match.group(2)
            used = {index}
            break
        if index + 1 < len(cells) and _PORT_RE.match(cells[index + 1]):
            ip, port = match.group(1), cells[index + 1]
            used = {index, index + 1}
            break
    if ip is None:
        return False
    if not _is_valid_proxy("%s:%s" % (ip, port)):
        return False
    before = sum(len(v) for v in buckets.values())
    protocol_text = " ".join(
        cell for index, cell in enumerate(cells) if index not in used)
    _appendCandidates(buckets, ip, port, protocol_text, "http")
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


class IphaiFetcher(BaseFetcher):
    """IP海 http://www.iphai.com/（页面全部 404，默认禁用）

    归档核实(2016/2019): 四个免费页 /free/ng /free/np /free/wg /free/wp 的
    "IP类型"列仅 HTTP/HTTPS, 无 socks 行/独立 socks 列表;
    历史 /socks.aspx 是需淘宝订单号的付费提取表单, 并非免费代理列表,
    因此不新增 socks 请求。若类型列或文本行出现 socks4/socks5 仍按 scheme 输出。
    """

    name = "iphai"
    url = "http://www.iphai.com/"
    enabled = True

    urls = [
        "http://www.iphai.com/free/ng",
        "http://www.iphai.com/free/np",
        "http://www.iphai.com/free/wg",
        "http://www.iphai.com/free/wp",
    ]

    def fetch(self):
        buckets = {"http": [], "socks5": [], "socks4": []}
        for index, url in enumerate(self.urls):
            try:
                r = WebRequest().get(url, timeout=10, retry_time=1)
                text = r.text or ""
                found = False
                # 按行解析以读取"IP类型"列
                for row in _ROW_PATTERN.findall(text):
                    cells = []
                    for cell in _CELL_PATTERN.findall(row):
                        plain = html.unescape(re.sub(r'<[^>]+>', ' ', cell))
                        cells.append(re.sub(r'\s+', ' ', plain))
                    if _appendRowCells(cells, buckets):
                        found = True
                if not found:
                    for ip, port in TABLE_PROXY_PATTERN.findall(text):
                        proxy = "%s:%s" % (ip, port)
                        if _is_valid_proxy(proxy):
                            buckets["http"].append(proxy)
                            found = True
                if not found:
                    _appendTextCandidates(buckets, text, "http")
            except Exception as e:
                logger.error("ProxyFetch - iphai: %s" % e)
            if index < len(self.urls) - 1:
                sleep(2)  # 页面之间限速
        proxies = buckets["http"] + buckets["socks5"] + buckets["socks4"]
        for proxy in self.yieldUniqueProxies(proxies):
            yield proxy


if __name__ == '__main__':
    for proxy in IphaiFetcher().fetch():
        print(proxy)
