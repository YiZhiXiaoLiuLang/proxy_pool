# -*- coding: utf-8 -*-
"""
-------------------------------------------------
   File Name：     fyvri.py
   Description :   Fyvri代理源
   Author :        JHao
   date：          2026/11/21
-------------------------------------------------
   Change Activity:
                   2026/11/21: 新增 fyvri 代理源
                   2026/12/19: 补充 classic/socks4.txt 与 socks5.txt 采集
-------------------------------------------------
"""
__author__ = 'JHao'

from fetcher.baseFetcher import BaseFetcher
from handler.logHandler import LogHandler
from util.webRequest import WebRequest

logger = LogHandler("fetcher")


class FyvriFetcher(BaseFetcher):
    """Fyvri Fresh Proxy List https://github.com/fyvri/fresh-proxy-list

    实测单轮约 24 万条, 存活率仅 0.2%, 会把验证队列打爆, 默认禁用。
    archive 分支 storage/classic/ 下提供 http.txt / socks4.txt / socks5.txt。
    """

    name = "fyvri"
    url = "https://github.com/fyvri/fresh-proxy-list"
    enabled = False

    # 采集顺序: HTTP -> SOCKS5 -> SOCKS4。
    # 同一 ip:port 在多个列表出现时按先到先得: HTTP 保持原有类型,
    # 同时出现在 socks4/socks5 时优先保留能力更全的 SOCKS5。
    urls = [
        (None, "https://raw.githubusercontent.com/fyvri/fresh-proxy-list/"
               "archive/storage/classic/http.txt"),
        ("socks5", "https://raw.githubusercontent.com/fyvri/fresh-proxy-list/"
                   "archive/storage/classic/socks5.txt"),
        ("socks4", "https://raw.githubusercontent.com/fyvri/fresh-proxy-list/"
                   "archive/storage/classic/socks4.txt"),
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
                logger.error("ProxyFetch - fyvri: %s" % e)


if __name__ == '__main__':
    for proxy in FyvriFetcher().fetch():
        print(proxy)
