# -*- coding: utf-8 -*-
"""
-------------------------------------------------
   File Name：     proxy5.py
   Description :   Proxy5代理源
   Author :        JHao
   date：          2026/11/21
-------------------------------------------------
   Change Activity:
                   2026/11/21: 新增 Proxy5 代理源
                   2026/12/19: 解析协议列, 支持 HTTP/SOCKS4/SOCKS5 及组合协议候选
-------------------------------------------------
"""
__author__ = 'JHao'

import re

from fetcher.baseFetcher import BaseFetcher
from handler.logHandler import LogHandler
from util.webRequest import WebRequest

logger = LogHandler("fetcher")

_PROTOCOL_PRIORITY = ("http", "socks5", "socks4")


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


class Proxy5Fetcher(BaseFetcher):
    """
    Proxy5 https://proxy5.net/cn/free-proxy

    实测当前页面表格列: IP、端口、协议(protocols)、匿名度、国家、延迟等;
    协议列观测到 HTTP、HTTPS、SOCKS4、SOCKS5 及多协议组合(如 "HTTP, SOCKS4, SOCKS5"),
    实测页面本身已混有 socks 代理(且站点无独立 socks 路径/查询参数, 过滤为前端 JS),
    因此直接从该页协议列分桶输出: 同时含 HTTP 与 SOCKS 时 HTTP 优先,
    随后 SOCKS5、SOCKS4(同 ip:port 框架中先到先得)。协议列缺失时按 HTTP 兜底。
    注意: 当前环境直接请求该站点可能返回 403(反爬拦截), 抓不到数据时暂时无候选;
    解析逻辑保留。
    """

    name = "proxy5"
    url = "https://proxy5.net/cn/free-proxy"
    enabled = True

    _ip_pattern = re.compile(r'^\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3}$')

    def fetch(self):
        buckets = {"http": [], "socks5": [], "socks4": []}
        try:
            tree = WebRequest().get(
                self.url, timeout=10, retry_time=1).tree
            if tree is not None:
                for tr in tree.xpath("//table//tr"):
                    # 兼容新布局 <td class="proxy-ip"> 与旧布局 <td><strong>
                    ip = "".join(tr.xpath("./td[1]//text()")).strip()
                    port = "".join(tr.xpath("./td[2]//text()")).strip()
                    # 第 3 列为协议列(HTTP/HTTPS/SOCKS4/SOCKS5 及组合)
                    protocols = "".join(tr.xpath("./td[3]//text()")).strip()
                    if self._ip_pattern.match(ip) and port.isdigit():
                        _appendCandidates(buckets, ip, port, protocols, "http")
        except Exception as e:
            logger.error("ProxyFetch - proxy5: %s" % e)
        proxies = buckets["http"] + buckets["socks5"] + buckets["socks4"]
        for proxy in self.yieldUniqueProxies(proxies):
            yield proxy


if __name__ == '__main__':
    for proxy in Proxy5Fetcher().fetch():
        print(proxy)
