# -*- coding: utf-8 -*-
"""
-------------------------------------------------
   File Name：     roosterkid.py
   Description :   Roosterkid代理源
   Author :        JHao
   date：          2026/11/21
-------------------------------------------------
   Change Activity:
                   2026/11/21: 新增 roosterkid 代理源
                   2026/12/19: 补充 SOCKS4_RAW.txt 与 SOCKS5_RAW.txt 采集
-------------------------------------------------
"""
__author__ = 'JHao'

from fetcher.baseFetcher import BaseFetcher
from handler.logHandler import LogHandler
from util.webRequest import WebRequest

logger = LogHandler("fetcher")


class RoosterkidFetcher(BaseFetcher):
    """Roosterkid OpenProxyList https://github.com/roosterkid/openproxylist

    仓库提供 HTTPS_RAW.txt / SOCKS4_RAW.txt / SOCKS5_RAW.txt 纯文本列表。
    """

    name = "roosterkid"
    url = "https://github.com/roosterkid/openproxylist"
    enabled = True

    # 采集顺序: HTTPS(HTTP 类) -> SOCKS5 -> SOCKS4。
    # 同一 ip:port 在多个列表出现时按先到先得: HTTP 类保持原有类型,
    # 同时出现在 socks4/socks5 时优先保留能力更全的 SOCKS5。
    urls = [
        (None, "https://raw.githubusercontent.com/roosterkid/openproxylist/main/HTTPS_RAW.txt"),
        ("socks5", "https://raw.githubusercontent.com/roosterkid/openproxylist/main/SOCKS5_RAW.txt"),
        ("socks4", "https://raw.githubusercontent.com/roosterkid/openproxylist/main/SOCKS4_RAW.txt"),
    ]

    def fetch(self):
        seen = set()
        for scheme, url in self.urls:
            try:
                r = WebRequest().get(url, timeout=10, retry_time=1)
                for proxy in self.parseProxiesFromText(r.text):
                    if proxy in seen:
                        continue
                    seen.add(proxy)
                    if scheme:
                        yield "%s://%s" % (scheme, proxy)
                    else:
                        yield proxy
            except Exception as e:
                logger.error("ProxyFetch - roosterkid: %s" % e)


if __name__ == '__main__':
    for proxy in RoosterkidFetcher().fetch():
        print(proxy)
