# -*- coding: utf-8 -*-
"""
-------------------------------------------------
   File Name：     qiyunip.py
   Description :   齐云代理代理源
   Author :        JHao
   date：          2026/11/21
-------------------------------------------------
   Change Activity:
                   2026/11/21: 新增 齐云代理 代理源
                   2026/12/19: 解析类型列, 兼容 socks4/socks5 类型输出, 默认 HTTP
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


class QiyunipFetcher(BaseFetcher):
    """
    齐云代理 https://www.qiyunip.com/freeProxy/

    实测免费列表表格列为 IP、PORT、匿名度、类型、属地位置、响应速度、录取时间,
    其中“类型”列目前只观测到 http/https; 站点没有独立免费 socks 列表页或筛选参数
    (/freeProxy/socks/ 等路径均返回同一页面, socks5 仅出现在付费产品说明中),
    因此不额外请求、不伪造 socks 接口。解析时仍读取第 4 列类型:
    出现 socks4/sk4/socks4a 输出 socks4://, socks5/sk5/socks5h 输出 socks5://,
    http/https 或缺省列保持裸 ip:port(HTTP)。
    """

    name = "qiyunip"
    url = "https://www.qiyunip.com/freeProxy/"
    enabled = True

    _ip_pattern = re.compile(r'^\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3}$')

    def fetch(self):
        buckets = {"http": [], "socks5": [], "socks4": []}
        try:
            tree = WebRequest().get(
                self.url, timeout=10, retry_time=1).tree
            if tree is not None:
                for tr in tree.xpath("//table//tr"):
                    cells = tr.xpath("./th | ./td")
                    if len(cells) < 2:
                        continue
                    ip = "".join(cells[0].xpath(".//text()")).strip()
                    port = "".join(cells[1].xpath(".//text()")).strip()
                    # 第 4 列为类型列(HTTP/HTTPS/SOCKS4/SOCKS5), 旧结构无该列时默认 HTTP
                    protocols = ""
                    if len(cells) > 3:
                        protocols = "".join(cells[3].xpath(".//text()")).strip()
                    if self._ip_pattern.match(ip) and port.isdigit():
                        _appendCandidates(buckets, ip, port, protocols, "http")
        except Exception as e:
            logger.error("ProxyFetch - qiyunip: %s" % e)
        proxies = buckets["http"] + buckets["socks5"] + buckets["socks4"]
        for proxy in self.yieldUniqueProxies(proxies):
            yield proxy


if __name__ == '__main__':
    for proxy in QiyunipFetcher().fetch():
        print(proxy)
