# -*- coding: utf-8 -*-
"""
-------------------------------------------------
   File Name：     proxytools.py
   Description :   ProxyTools代理源
   Author :        JHao
   date：          2026/11/21
-------------------------------------------------
   Change Activity:
                   2026/11/21: 新增 ProxyTools 代理源
                   2026/12/19: 新增 /proxy/socks 采集, 按代理类型列输出 HTTP/SOCKS 候选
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


class ProxyToolsFetcher(BaseFetcher):
    """
    ProxyTools https://cn.proxy-tools.com/

    实测页面表格第 3 列为“代理类型”(HTTP/HTTPS/SOCKS4/SOCKS5):
    - /proxy 为 HTTP 代理列表;
    - /proxy/socks 为独立 SOCKS 列表(含 SOCKS4、SOCKS5, 共 30 页), 本次取第 1 页。
    注意: 这些页面端口在 td[2] 中是“显示端口”按钮, 真实端口藏于需过验证码的
    modal(showPorts)之后, HTML 中没有端口; 旧实现硬编码 80 不可信, 这里只解析
    真实端口, 解析不到则跳过。若站点改为直接返回端口可直接启用。
    """

    name = "proxytools"
    url = "https://cn.proxy-tools.com/"

    # 实测端口被隐藏, 保留 enabled 状态与解析逻辑, 拿到真实端口即可产出候选
    enabled = True

    _ip_pattern = re.compile(r'^\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3}$')

    def fetch(self):
        # (url, 页面默认协议); /proxy/socks 响应行一般自带类型列, 缺失时按 socks5 处理
        tasks = [("https://cn.proxy-tools.com/proxy", "http")]
        tasks.extend(
            ("https://cn.proxy-tools.com/proxy?page=%d" % i, "http")
            for i in range(2, 9)
        )
        tasks.append(("https://cn.proxy-tools.com/proxy/socks", "socks5"))
        buckets = {"http": [], "socks5": [], "socks4": []}
        for index, (url, default_type) in enumerate(tasks):
            try:
                if index:
                    sleep(5)  # 有频控, 每页之间休眠
                tree = WebRequest().get(url, timeout=10, retry_time=1).tree
                if tree is None:
                    continue
                for tr in tree.xpath("//table//tr"):
                    ip = "".join(tr.xpath("./td[1]//text()")).strip()
                    port = "".join(tr.xpath("./td[2]//text()")).strip()
                    # 第 3 列为代理类型, 支持 HTTP/HTTPS/SOCKS4/SOCKS5 及多协议组合
                    protocol = "".join(tr.xpath("./td[3]//text()")).strip()
                    # 端口必须是真实数字, 不硬编码 80
                    if self._ip_pattern.match(ip) and port.isdigit():
                        _appendCandidates(buckets, ip, port, protocol, default_type)
            except Exception as e:
                logger.error("ProxyFetch - proxytools: %s" % e)
        proxies = buckets["http"] + buckets["socks5"] + buckets["socks4"]
        for proxy in self.yieldUniqueProxies(proxies):
            yield proxy


if __name__ == '__main__':
    for proxy in ProxyToolsFetcher().fetch():
        print(proxy)
