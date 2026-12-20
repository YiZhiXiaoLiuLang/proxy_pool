# -*- coding: utf-8 -*-
"""
-------------------------------------------------
   File Name：     coderbusy.py
   Description :   CoderBusy代理源
   Author :        JHao
   date：          2026/11/21
-------------------------------------------------
   Change Activity:
                   2026/11/21: 新增 CoderBusy 代理源
                   2026/12/19: 解析表格"类型"列中的 socks4/socks5, 保留文本 scheme; 站点无 socks 接口
-------------------------------------------------
"""
__author__ = 'JHao'

import html
import re

from fetcher.baseFetcher import BaseFetcher
from handler.logHandler import LogHandler
from util.webRequest import WebRequest

logger = LogHandler("fetcher")

IP_PORT_PATTERN = re.compile(r'^\d{1,3}(?:\.\d{1,3}){3}:\d{2,5}$')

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
    """解析一行单元格: 定位 ip/port, 剩余单元格中的类型列决定协议"""
    cells = [cell for cell in cells if cell]
    ip = port = None
    used = set()
    for index, cell in enumerate(cells):
        if index + 1 >= len(cells):
            break
        candidate = "%s:%s" % (cell, cells[index + 1])
        if _is_valid_proxy(candidate):
            ip, port = cell, cells[index + 1]
            used = {index, index + 1}
            break
    if ip is None:
        return False
    before = sum(len(v) for v in buckets.values())
    protocol_text = " ".join(
        cell for index, cell in enumerate(cells) if index not in used)
    _appendCandidates(buckets, ip, port, protocol_text, "http")
    return sum(len(v) for v in buckets.values()) > before


def _appendTextCandidates(buckets, text):
    """文本兜底: 保留行内 socks scheme, 裸 ip:port 按 HTTP 处理"""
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
            protocols = _normalizeProtocols("", "http")
        for proxy_type in protocols:
            buckets[proxy_type].append(_formatProxy(ip, port, proxy_type))


class CoderBusyFetcher(BaseFetcher):
    """码农代理 https://proxy.coderbusy.com/（站点域名已失效，默认禁用）

    归档核实(2017/2020): 列表只有"类型"列, 取值 HTTP/HTTPS,
    站点无 socks 列表/筛选参数/协议接口, 因此不额外请求 socks 页面;
    若响应类型列出现 socks4/socks5 或文本行带 scheme, 解析时仍会正确输出。
    """

    name = "coderbusy"
    url = "https://proxy.coderbusy.com/"
    enabled = True

    def fetch(self):
        buckets = {"http": [], "socks5": [], "socks4": []}
        try:
            r = WebRequest().get(self.url, timeout=10, retry_time=1)
            text = r.text or ""
            found = False
            tree = r.tree
            if tree is not None:
                for tr in tree.xpath('.//table//tr'):
                    cells = [''.join(td.xpath('.//text()')).strip()
                             for td in tr.xpath('./td')]
                    if _appendRowCells(cells, buckets):
                        found = True
            if not found:
                # 无 tree 或结构变化时按 HTML 表格文本解析
                for row in _ROW_PATTERN.findall(text):
                    cells = []
                    for cell in _CELL_PATTERN.findall(row):
                        plain = html.unescape(re.sub(r'<[^>]+>', ' ', cell))
                        cells.append(re.sub(r'\s+', ' ', plain).strip())
                    if _appendRowCells(cells, buckets):
                        found = True
            if not found:
                _appendTextCandidates(buckets, text)
        except Exception as e:
            logger.error("ProxyFetch - coderbusy: %s" % e)
        proxies = buckets["http"] + buckets["socks5"] + buckets["socks4"]
        for proxy in self.yieldUniqueProxies(proxies):
            yield proxy


if __name__ == '__main__':
    for proxy in CoderBusyFetcher().fetch():
        print(proxy)
