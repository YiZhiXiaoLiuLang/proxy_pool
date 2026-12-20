# -*- coding: utf-8 -*-
"""
-------------------------------------------------
   File Name：     proxydb.py
   Description :   ProxyDB代理源
   Author :        JHao
   date：          2026/11/21
-------------------------------------------------
   Change Activity:
                   2026/11/21: 新增 ProxyDB 代理源
                   2026/12/19: 支持按 protocol 字段/协议列采集 socks4/socks5 代理
-------------------------------------------------
"""
__author__ = 'JHao'

import re

from fetcher.baseFetcher import BaseFetcher
from handler.logHandler import LogHandler
from util.webRequest import WebRequest

logger = LogHandler("fetcher")


class ProxydbFetcher(BaseFetcher):
    """ProxyDB https://proxydb.net/

    实测: 原 POST /list JSON 接口已返回 404(接口变更), 首页
    https://proxydb.net/?offset=N 仍提供 HTML 表格数据, 因此 POST 失败时
    回退解析首页表格, 保证数据可用。页面协议列/接口 protocol 字段含
    HTTP/HTTPS/SOCKS5 等值, 支持输出对应 socks4/socks5 候选。
    """

    name = "proxydb"
    url = "https://proxydb.net/list"

    enabled = True

    api = "https://proxydb.net/list"
    page_url = "https://proxydb.net/?offset=%d"
    page_count = 2

    @staticmethod
    def _isHttpProxy(protocol):
        """只保留 http/https 协议"""
        if not protocol:
            return True
        return "http" in str(protocol).lower()

    @staticmethod
    def _parseProtocols(protocol):
        """解析 protocol 字段/协议列为候选类型列表

        空值默认 HTTP; 按 HTTP -> SOCKS5 -> SOCKS4 排序, socks4/sk4/socks4a
        归为 socks4, socks5/sk5/socks5h 归为 socks5。
        """
        if isinstance(protocol, (list, tuple, set)):
            text = " ".join(str(item) for item in protocol)
        else:
            text = str(protocol or "")
        if not text.strip():
            return [None]
        tokens = re.findall(r"[a-z0-9]+", text.lower())
        has_http = has_socks4 = has_socks5 = False
        for token in tokens:
            if token in ("http", "https"):
                has_http = True
            elif token == "sk4" or token.startswith("socks4"):
                has_socks4 = True
            elif token == "sk5" or token.startswith("socks5"):
                has_socks5 = True
        types = []
        if has_http:
            types.append(None)
        if has_socks5:
            types.append("socks5")
        if has_socks4:
            types.append("socks4")
        return types

    @staticmethod
    def _typedProxies(ip, port, protocol):
        """将单条 ip/port/protocol 转为候选代理列表(保持排序)"""
        proxies = []
        for proxy_type in ProxydbFetcher._parseProtocols(protocol):
            if proxy_type:
                proxies.append("%s://%s:%s" % (proxy_type, ip, port))
            else:
                proxies.append("%s:%s" % (ip, port))
        return proxies

    def fetch(self):
        """抓取 2 页, 跨页去重"""
        seen = set()
        for index in range(self.page_count):
            for proxy in self.fetchPage(index):
                if proxy not in seen:
                    seen.add(proxy)
                    yield proxy

    def fetchPage(self, index):
        """抓取单页: 优先 POST JSON 接口, 失败回退首页 HTML 表格"""
        try:
            payload = {"protocols": [], "anonlvls": [], "offset": index * 30}
            r = WebRequest().post(self.api, json=payload, timeout=10, retry_time=1)
            data = r.json
            if isinstance(data, dict) and isinstance(data.get("proxies"), list):
                for each in data["proxies"]:
                    if not isinstance(each, dict):
                        continue
                    ip = each.get("ip")
                    port = each.get("port")
                    if not ip or not port:
                        continue
                    protocol = each.get("protocol")
                    if protocol is None:
                        protocol = each.get("protocols")
                    for proxy in self._typedProxies(ip, port, protocol):
                        yield proxy
                return

            # JSON 接口不可用时回退解析首页 HTML 表格
            for proxy in self.parsePageHtml(index):
                yield proxy
        except Exception as e:
            logger.error("ProxyFetch - proxydb: %s" % e)

    def parsePageHtml(self, index):
        """解析首页表格: td[1]=ip, td[2]=port(链接文本), td[3]=协议"""
        r = WebRequest().get(self.page_url % (index * 30), timeout=10, retry_time=1)
        tree = r.tree
        if tree is None:
            return
        for tr in tree.xpath("//table//tr"):
            ip = "".join(tr.xpath("./td[1]//text()")).strip()
            port_nodes = tr.xpath("./td[2]//a/text()")
            if port_nodes:
                port = "".join(port_nodes).strip()
            else:
                port = "".join(tr.xpath("./td[2]//text()")).strip()
            protocol = "".join(tr.xpath("./td[3]//text()")).strip()
            if ip and port:
                for proxy in self._typedProxies(ip, port, protocol):
                    yield proxy


if __name__ == '__main__':
    for proxy in ProxydbFetcher().fetch():
        print(proxy)
