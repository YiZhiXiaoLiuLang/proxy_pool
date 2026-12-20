# -*- coding: utf-8 -*-
"""
-------------------------------------------------
   File Name：     jiangxianli.py
   Description :   免费代理库代理源
   Author :        JHao
   date：          2026/11/21
-------------------------------------------------
   Change Activity:
                   2026/11/21: 新增 jiangxianli 代理源
                   2026/12/19: 识别表格类型列的 socks4/socks5; 归档站点无 socks 筛选接口
-------------------------------------------------
"""
__author__ = 'JHao'

import re

from fetcher.baseFetcher import BaseFetcher
from handler.logHandler import LogHandler
from util.webRequest import WebRequest

logger = LogHandler("fetcher")

_IP_RE = re.compile(r'^\d{1,3}(?:\.\d{1,3}){3}$')
_PORT_RE = re.compile(r'^\d{2,5}$')
_PROTOCOL_PRIORITY = ("http", "socks5", "socks4")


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


class JiangxianliFetcher(BaseFetcher):
    """
    免费代理库 http://ip.jiangxianli.com/

    实测结论: 站点连接被对方重置(Connection reset), 已无法访问;
    Wayback 归档(2020/2022) 筛选仅提供 ?protocol=http / ?protocol=https,
    没有 socks 筛选参数或独立 socks 列表, 因此不额外请求 socks 页面。
    表格第 4 列(类型)若出现 SOCKS4/SOCKS5 则按 scheme 输出。
    """

    name = "jiangxianli"
    url = "http://ip.jiangxianli.com/"
    enabled = True

    def fetch(self):
        url = "http://ip.jiangxianli.com/?country=中国&page=1"
        try:
            r = WebRequest().get(url, timeout=10, retry_time=1)
            tree = r.tree
            if tree is None:
                return

            buckets = {"http": [], "socks5": [], "socks4": []}
            for index, tr in enumerate(tree.xpath("//table//tr")):
                if index == 0:
                    continue
                tds = [each.strip() for each in tr.xpath("./td/text()")]
                if len(tds) < 2:
                    continue
                ip, port = tds[0], tds[1]
                if not _IP_RE.match(ip) or not _PORT_RE.match(port):
                    continue
                # 归档表结构: IP/端口/匿名度/类型(第 4 列), 简化表可能把类型放第 3 列
                proxy_type = tds[3] if len(tds) > 3 else ""
                if not _normalizeProtocols(proxy_type):
                    for cell in tds[2:4]:
                        if _normalizeProtocols(cell):
                            proxy_type = cell
                            break
                _appendCandidates(buckets, ip, port, proxy_type, "http")

            proxies = buckets["http"] + buckets["socks5"] + buckets["socks4"]
            for proxy in self.yieldUniqueProxies(proxies):
                yield proxy
        except Exception as e:
            logger.error("ProxyFetch - %s: %s" % (self.name, e))


if __name__ == '__main__':
    for proxy in JiangxianliFetcher().fetch():
        print(proxy)
