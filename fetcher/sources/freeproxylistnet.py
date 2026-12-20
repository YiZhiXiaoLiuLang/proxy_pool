# -*- coding: utf-8 -*-
"""
-------------------------------------------------
   File Name：     freeproxylistnet.py
   Description :   FreeProxyListNet代理源
   Author :        JHao
   date：          2026/11/21
-------------------------------------------------
   Change Activity:
                   2026/11/21: 新增 FreeProxyListNet 代理源
                   2026/12/19: 按协议列识别 HTTP/SOCKS4/SOCKS5, 并采集 socks-proxy.html
-------------------------------------------------
"""
__author__ = 'JHao'

import re

from fetcher.baseFetcher import BaseFetcher
from handler.logHandler import LogHandler
from util.webRequest import WebRequest

logger = LogHandler("fetcher")

_PROTOCOL_PRIORITY = ("http", "socks5", "socks4")

_HOST_PORT_RE = re.compile(
    r'(?<![\d.])(\d{1,3}(?:\.\d{1,3}){3}):(\d{2,5})(?!\d)')

_TEXT_PROXY_RE = re.compile(
    r'(?i)(?:(?<![a-z0-9])(socks4a?|sk4|socks5h?|sk5)://)?'
    r'(?<![\d.])(\d{1,3}(?:\.\d{1,3}){3})(?:\s*:\s*|\s+)(\d{2,5})(?!\d)')

_ROW_PATTERN = re.compile(r'<tr\b[^>]*>([\s\S]*?)</tr>', re.I)
_CELL_PATTERN = re.compile(r'<t[dh]\b[^>]*>([\s\S]*?)</t[dh]>', re.I)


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


def _appendTextCandidates(buckets, text, default="http"):
    """文本兜底: 解析 ip:port, 带 socks scheme 时保留 scheme, 否则按 default 归类"""
    if not text:
        return
    for scheme, ip, port in _TEXT_PROXY_RE.findall(text):
        scheme = (scheme or "").lower()
        if scheme.startswith("socks4") or scheme == "sk4":
            buckets["socks4"].append("socks4://%s:%s" % (ip, port))
        elif scheme.startswith("socks5") or scheme == "sk5":
            buckets["socks5"].append("socks5://%s:%s" % (ip, port))
        else:
            _appendCandidates(buckets, ip, port, "", default)


def _appendRowCells(cells, buckets, default_type="http"):
    """从一行单元格中提取 IP:Port 及协议列内容"""
    host = port = None
    for cell in cells:
        match = _HOST_PORT_RE.search(cell)
        if match:
            host, port = match.group(1), match.group(2)
            break
    if host is None:
        return
    protocols = [cell for cell in cells if _normalizeProtocols(cell)]
    if protocols:
        _appendCandidates(buckets, host, port, " ".join(protocols), default_type)
    else:
        _appendCandidates(buckets, host, port, "", default_type)


def _parseTableRows(tree, buckets, default_type="http"):
    """从 lxml 表格行提取 IP:Port 与协议列(HTTP/HTTPS/SOCKS4/SOCKS5)"""
    if tree is None:
        return
    for tr in tree.xpath("//table//tr"):
        cells = ["".join(td.xpath(".//text()")).strip()
                 for td in tr.xpath("./td")]
        if cells:
            _appendRowCells(cells, buckets, default_type)


def _parseTableRowsFromText(text, buckets, default_type="http"):
    """无 tree 时从 HTML 文本解析表格行, 识别协议列"""
    if not text:
        return
    for row in _ROW_PATTERN.findall(text):
        cells = []
        for cell in _CELL_PATTERN.findall(row):
            plain = re.sub(r'<[^>]+>', '', cell)
            cells.append(re.sub(r'\s+', ' ', plain).strip())
        if cells:
            _appendRowCells(cells, buckets, default_type)


class FreeProxyListNetFetcher(BaseFetcher):
    """
    FreeProxyListNet https://free-proxy-list.net/

    注意: 当前环境该站点仅解析到 IPv6 地址且连接失败(两次实测均超时),
    抓不到任何数据, 因此暂时禁用; 解析逻辑保留, 网络恢复后可直接启用。
    主页面表格带 Protocol 列(HTTP/SOCKS4/SOCKS5), 另有独立 socks 列表页
    /socks-proxy.html(Version 列), 两处均解析。
    """

    name = "freeproxylistnet"
    url = "https://free-proxy-list.net/"
    enabled = True
    socks_url = "https://free-proxy-list.net/socks-proxy.html"

    @staticmethod
    def _parseMainResponse(r, buckets):
        """解析主页面: 优先表格协议列, 兼容 raw textarea 与全文正则兜底"""
        tree = r.tree
        if tree is not None:
            before = sum(len(v) for v in buckets.values())
            _parseTableRows(tree, buckets)
            if sum(len(v) for v in buckets.values()) > before:
                return
            nodes = tree.xpath("//*[@id='raw']/div/div/div[2]/textarea/text()")
            if nodes:
                before = sum(len(v) for v in buckets.values())
                _appendTextCandidates(buckets, "".join(nodes))
                if sum(len(v) for v in buckets.values()) > before:
                    return
        before = sum(len(v) for v in buckets.values())
        _parseTableRowsFromText(r.text or "", buckets)
        if sum(len(v) for v in buckets.values()) > before:
            return
        _appendTextCandidates(buckets, r.text or "")

    def fetch(self):
        buckets = {"http": [], "socks5": [], "socks4": []}
        try:
            r = WebRequest().get(self.url, timeout=10, retry_time=1)
            self._parseMainResponse(r, buckets)
        except Exception as e:
            logger.error("ProxyFetch - freeproxylistnet: %s" % e)
        # 独立 socks 页面单独兜底, 请求失败不影响已采集的 HTTP 结果
        try:
            r = WebRequest().get(self.socks_url, timeout=10, retry_time=1)
            before = sum(len(v) for v in buckets.values())
            _parseTableRows(r.tree, buckets)
            if sum(len(v) for v in buckets.values()) == before:
                _parseTableRowsFromText(r.text or "", buckets)
        except Exception as e:
            logger.error("ProxyFetch - freeproxylistnet socks: %s" % e)
        proxies = buckets["http"] + buckets["socks5"] + buckets["socks4"]
        for proxy in self.yieldUniqueProxies(proxies):
            yield proxy


if __name__ == '__main__':
    for proxy in FreeProxyListNetFetcher().fetch():
        print(proxy)
