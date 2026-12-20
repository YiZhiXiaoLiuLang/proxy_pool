# -*- coding: utf-8 -*-
"""
-------------------------------------------------
   File Name：     thespeedx.py
   Description :   TheSpeedX代理源
   Author :        JHao
   date：          2026/11/21
-------------------------------------------------
   Change Activity:
                   2026/11/21: 新增 thespeedx 代理源
                   2026/12/19: 补充 socks4.txt 与 socks5.txt 采集
-------------------------------------------------
"""
__author__ = 'JHao'

from fetcher.baseFetcher import BaseFetcher
from handler.logHandler import LogHandler
from util.webRequest import WebRequest

logger = LogHandler("fetcher")


class TheSpeedXFetcher(BaseFetcher):
    """TheSpeedX SOCKS-List https://github.com/TheSpeedX/SOCKS-List

    仓库提供 http.txt / socks4.txt / socks5.txt 三个纯文本列表。
    """

    name = "thespeedx"
    url = "https://github.com/TheSpeedX/SOCKS-List"
    enabled = True

    # 采集顺序: HTTP -> SOCKS5 -> SOCKS4。
    # 同一 ip:port 在多个列表出现时按先到先得: HTTP 保持原有类型,
    # 同时出现在 socks4/socks5 时优先保留能力更全的 SOCKS5。
    urls = [
        (None, "https://raw.githubusercontent.com/TheSpeedX/SOCKS-List/master/http.txt"),
        ("socks5", "https://raw.githubusercontent.com/TheSpeedX/SOCKS-List/master/socks5.txt"),
        ("socks4", "https://raw.githubusercontent.com/TheSpeedX/SOCKS-List/master/socks4.txt"),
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
                logger.error("ProxyFetch - thespeedx: %s" % e)


if __name__ == '__main__':
    for proxy in TheSpeedXFetcher().fetch():
        print(proxy)
