# -*- coding: utf-8 -*-
"""
-------------------------------------------------
   File Name：     proxylistplus.py
   Description :   ProxyListPlus代理源
   Author :        JHao
   date：          2026/11/21
-------------------------------------------------
   Change Activity:
                   2026/11/21: 新增 ProxyListPlus 代理源
                   2026/12/19: 新增 socks 列表页采集, 按类型列输出 socks4:// / socks5://
-------------------------------------------------
"""
__author__ = 'JHao'

import re
from time import sleep

from fetcher.baseFetcher import BaseFetcher
from handler.logHandler import LogHandler
from util.webRequest import WebRequest

logger = LogHandler("fetcher")

_PROTOCOL_PRIORITY = ("http", "socks5", "socks4")

_IP_PATTERN = re.compile(r'^\d{1,3}(?:\.\d{1,3}){3}$')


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


class ProxyListPlusFetcher(BaseFetcher):
    """
    ProxyListPlus https://list.proxylistplus.com/

    实测:
    - Fresh-HTTP-Proxy-List 页表格只有 IP/Port/Anonymity/Country/... 无协议列,
      均按 HTTP 候选输出。
    - 独立 socks 页 /Socks-List-1、/Socks-List-2 的表格含 Type 列
      (观测值为 Socks5, 站点标题称含 SOCKS4/5), 按该列输出 socks4:// / socks5://;
      类型列缺失时按 socks5 处理。两类请求独立容错, socks 请求失败不影响 HTTP 结果。
    """

    name = "proxylistplus"
    url = "https://list.proxylistplus.com/"

    _http_pattern = re.compile(
        r'<td>(\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3})</td>[\s\S]*?<td>(\d+)</td>')
    _row_pattern = re.compile(r'<tr\b[^>]*>([\s\S]*?)</tr>', re.I)
    _cell_pattern = re.compile(r'<t[dh]\b[^>]*>([\s\S]*?)</t[dh]>', re.I)

    @staticmethod
    def _appendRowCandidates(cells, buckets, default_type):
        """从一行单元格中定位 IP、紧随端口及其后的协议/类型内容"""
        for index, cell in enumerate(cells):
            if not _IP_PATTERN.match(cell):
                continue
            if index + 1 >= len(cells) or not cells[index + 1].isdigit():
                break
            protocols = " ".join(cells[index + 2:])
            _appendCandidates(
                buckets, cell, cells[index + 1], protocols, default_type)
            break

    @classmethod
    def _parseTableRows(cls, tree, buckets, default_type):
        """解析 lxml 表格行"""
        if tree is None:
            return
        for tr in tree.xpath("//table//tr"):
            cells = ["".join(td.xpath(".//text()")).strip()
                     for td in tr.xpath("./td")]
            if cells:
                cls._appendRowCandidates(cells, buckets, default_type)

    @classmethod
    def _parseTableRowsFromText(cls, text, buckets, default_type):
        """无 tree 时从 HTML 文本解析表格行(兼容单测及简化响应)"""
        if not text:
            return
        for row in cls._row_pattern.findall(text):
            cells = []
            for cell in cls._cell_pattern.findall(row):
                plain = re.sub(r'<[^>]+>', '', cell)
                cells.append(re.sub(r'\s+', ' ', plain).strip())
            if cells:
                cls._appendRowCandidates(cells, buckets, default_type)

    def fetch(self):
        # (url, 是否为 socks 列表页)
        tasks = [
            ("https://list.proxylistplus.com/Fresh-HTTP-Proxy-List-1", False),
            ("https://list.proxylistplus.com/Fresh-HTTP-Proxy-List-2", False),
            ("https://list.proxylistplus.com/Socks-List-1", True),
            ("https://list.proxylistplus.com/Socks-List-2", True),
        ]
        buckets = {"http": [], "socks5": [], "socks4": []}
        for index, (url, is_socks) in enumerate(tasks):
            try:
                if index:
                    sleep(2)  # 有频控, 每次请求之间必须间隔, 否则后续页取不到数据
                r = WebRequest().get(url, timeout=10, retry_time=1)
                if is_socks:
                    before = sum(len(v) for v in buckets.values())
                    self._parseTableRows(r.tree, buckets, "socks5")
                    if sum(len(v) for v in buckets.values()) == before:
                        self._parseTableRowsFromText(
                            r.text or "", buckets, "socks5")
                else:
                    # HTTP 列表页无协议列, 保持原有正则提取裸 ip:port
                    found = self._http_pattern.findall(r.text or "")
                    for ip, port in found:
                        buckets["http"].append("%s:%s" % (ip, port))
            except Exception as e:
                logger.error("ProxyFetch - proxylistplus: %s" % e)
        proxies = buckets["http"] + buckets["socks5"] + buckets["socks4"]
        for proxy in self.yieldUniqueProxies(proxies):
            yield proxy


if __name__ == '__main__':
    for proxy in ProxyListPlusFetcher().fetch():
        print(proxy)
