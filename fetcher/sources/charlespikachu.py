# -*- coding: utf-8 -*-
"""
-------------------------------------------------
   File Name：     charlespikachu.py
   Description :   CharlesPikachu freeproxy代理源
   Author :        JHao
   date：          2026/11/21
-------------------------------------------------
   Change Activity:
                   2026/11/21: 新增 CharlesPikachu 代理源
                   2026/12/19: 支持按 protocol 字段采集 socks4/socks5 代理
-------------------------------------------------
"""
__author__ = 'JHao'

import re

from fetcher.baseFetcher import BaseFetcher
from handler.logHandler import LogHandler
from util.webRequest import WebRequest

logger = LogHandler("fetcher")


class CharlesPikachuFetcher(BaseFetcher):
    """CharlesPikachu freeproxy https://github.com/CharlesPikachu/freeproxy

    实测: 返回 {"data": [{ip, port, protocol}, ...]}, protocol 可能是
    "Http" / "Https" / "Socks4" / "Socks5" 等组合值。
    """

    name = "charlespikachu"
    url = "https://github.com/CharlesPikachu/freeproxy"

    enabled = True

    api = ("https://raw.githubusercontent.com/CharlesPikachu/"
           "freeproxy/master/proxies.json")

    @staticmethod
    def _parseProtocols(protocol):
        """解析 protocol 字段为候选类型列表

        按 HTTP -> SOCKS5 -> SOCKS4 排序: 同一 ip:port 多种协议时,
        HTTP 候选优先保留原有类型, sock4/sock5 同时存在则优先能力更全的
        SOCKS5。socks4/sk4/socks4a 归为 socks4, socks5/sk5/socks5h 归为
        socks5。
        """
        tokens = re.findall(r"[a-z0-9]+", str(protocol or "").lower())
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

    def fetch(self):
        try:
            r = WebRequest().get(self.api, timeout=10, retry_time=1)
            payload = r.json
            if not isinstance(payload, dict):
                return
            proxies = []
            for each in payload.get("data", []):
                if not isinstance(each, dict):
                    continue
                ip = each.get("ip")
                port = each.get("port")
                if not ip or not port:
                    continue
                for proxy_type in self._parseProtocols(each.get("protocol")):
                    if proxy_type:
                        proxies.append("%s://%s:%s" % (proxy_type, ip, port))
                    else:
                        proxies.append("%s:%s" % (ip, port))

            for proxy in self.yieldUniqueProxies(proxies):
                yield proxy
        except Exception as e:
            logger.error("ProxyFetch - charlespikachu: %s" % e)


if __name__ == '__main__':
    for proxy in CharlesPikachuFetcher().fetch():
        print(proxy)
