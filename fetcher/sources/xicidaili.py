# -*- coding: utf-8 -*-
"""
-------------------------------------------------
   File Name：     xicidaili.py
   Description :   西刺代理代理源
   Author :        JHao
   date：          2026/11/21
-------------------------------------------------
   Change Activity:
                   2026/11/21: 新增 西刺代理 代理源
                   2026/12/19: 解析表格类型列的 socks4/socks5 并保留文本 scheme; 站点无 socks 列表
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

IP_PATTERN = re.compile(r'^\d{1,3}(?:\.\d{1,3}){3}$')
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


def _bucketOf(proxy):
    if proxy.startswith("socks5://"):
        return "socks5"
    if proxy.startswith("socks4://"):
        return "socks4"
    return "http"


def _appendCandidates(buckets, host, port, protocols, default="http"):
    """按类型分桶收集: 同一 ip:port 先 HTTP 后 SOCKS5 再 SOCKS4"""
    for proxy_type in _normalizeProtocols(protocols, default):
        buckets[proxy_type].append(_formatProxy(host, port, proxy_type))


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


class XicidailiFetcher(BaseFetcher):
    """西刺代理 https://www.xicidaili.com/（返回反爬 JS 跳转页，默认禁用）

    归档核实(2015/2017): /nn/ /nt/ 表格含"类型"列, 取值仅 HTTP/HTTPS;
    导航中 /qq/ 虽标注"SOCKS代理", 但该页标题/类型列实为"QQ代理"(HTTP QQ代理),
    未发现 socks4/socks5 列表页或筛选参数, 因此不额外请求 socks URL;
    若表格类型列出现 socks4/socks5(含 sk4/sk5/socks4a/socks5h)则按 scheme 输出。
    """

    name = "xicidaili"
    url = "https://www.xicidaili.com/"
    enabled = True

    urls = [
        "https://www.xicidaili.com/nn/",  # 高匿
        "https://www.xicidaili.com/nt/",  # 透明
    ]

    def fetch(self):
        buckets = {"http": [], "socks5": [], "socks4": []}
        for index, url in enumerate(self.urls):
            try:
                r = WebRequest().get(url, timeout=10, retry_time=1)
                text = r.text or ""
                tree = r.tree
                found = False
                if tree is not None:
                    # 表格首行是表头, position()>1 跳过
                    for tr in tree.xpath('.//table[@id="ip_list"]//tr[position()>1]'):
                        for proxy in self._parse_row(tr):
                            buckets[_bucketOf(proxy)].append(proxy)
                            found = True
                if not found:
                    # 无 tree 时按 HTML 行解析, 同样识别类型列
                    for row in _ROW_PATTERN.findall(text):
                        cells = []
                        for cell in _CELL_PATTERN.findall(row):
                            plain = html.unescape(
                                re.sub(r'<[^>]+>', ' ', cell))
                            cells.append(re.sub(r'\s+', ' ', plain).strip())
                        for proxy in self._parse_cells(cells):
                            buckets[_bucketOf(proxy)].append(proxy)
                            found = True
                if not found:
                    _appendTextCandidates(buckets, text, "http")
            except Exception as e:
                logger.error("ProxyFetch - xicidaili: %s" % e)
            if index < len(self.urls) - 1:
                sleep(2)  # 页面之间限速
        proxies = buckets["http"] + buckets["socks5"] + buckets["socks4"]
        for proxy in self.yieldUniqueProxies(proxies):
            yield proxy

    @staticmethod
    def _parse_cells(cells):
        """从单元格列表提取 ip:port 并按类型列(其余单元格)输出候选"""
        ip = port = None
        used = set()
        for index, cell in enumerate(cells):
            if not IP_PATTERN.match(cell):
                continue
            if index + 1 >= len(cells):
                continue
            port_cell = cells[index + 1]
            if port_cell.isdigit() and 0 < int(port_cell) < 65536:
                ip, port = cell, port_cell
                used = {index, index + 1}
                break
        if ip is None:
            return []
        protocol_text = " ".join(
            cell for index, cell in enumerate(cells) if index not in used)
        candidates = []
        for proxy_type in _normalizeProtocols(protocol_text, "http"):
            candidates.append(_formatProxy(ip, port, proxy_type))
        return candidates

    @classmethod
    def _parse_row(cls, tr):
        """从表格行中提取 ip:port, 跳过国家/位置等非 IP 单元格"""
        cells = [''.join(td.xpath('.//text()')).strip() for td in tr.xpath('./td')]
        return cls._parse_cells(cells)


if __name__ == '__main__':
    for proxy in XicidailiFetcher().fetch():
        print(proxy)
