# -*- coding: utf-8 -*-
"""
-------------------------------------------------
   File Name：     monosans.py
   Description :   Monosans代理源
   Author :        JHao
   date：          2026/11/21
-------------------------------------------------
   Change Activity:
                   2026/11/21: 新增 monosans 代理源
                   2026/12/19: 补充 proxies/socks4.txt 与 socks5.txt 采集
-------------------------------------------------
"""
__author__ = 'JHao'

from fetcher.baseFetcher import BaseFetcher
from handler.logHandler import LogHandler
from util.webRequest import WebRequest

logger = LogHandler("fetcher")


class MonosansFetcher(BaseFetcher):
    """Monosans Proxy List https://github.com/monosans/proxy-list

    仓库 proxies/ 下提供 http.txt / socks4.txt / socks5.txt。
    """

    name = "monosans"
    url = "https://github.com/monosans/proxy-list"
    enabled = True

    # 采集顺序: HTTP -> SOCKS5 -> SOCKS4。
    # 同一 ip:port 在多个列表出现时按先到先得: HTTP 保持原有类型,
    # 同时出现在 socks4/socks5 时优先保留能力更全的 SOCKS5。
    urls = [
        (None, "https://raw.githubusercontent.com/monosans/proxy-list/main/proxies/http.txt"),
        ("socks5", "https://raw.githubusercontent.com/monosans/proxy-list/main/proxies/socks5.txt"),
        ("socks4", "https://raw.githubusercontent.com/monosans/proxy-list/main/proxies/socks4.txt"),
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
                logger.error("ProxyFetch - monosans: %s" % e)


if __name__ == '__main__':
    for proxy in MonosansFetcher().fetch():
        print(proxy)
