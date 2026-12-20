# -*- coding: utf-8 -*-
"""
-------------------------------------------------
   File Name：     proxiflyraw.py
   Description :   Proxifly Raw文本代理源
   Author :        JHao
   date：          2026/11/21
-------------------------------------------------
   Change Activity:
                   2026/11/21: 新增 proxifly_raw 代理源
                   2026/12/19: 补充 protocols/socks4 与 socks5 采集
-------------------------------------------------
"""
__author__ = 'JHao'

from fetcher.baseFetcher import BaseFetcher
from handler.logHandler import LogHandler
from util.webRequest import WebRequest

logger = LogHandler("fetcher")


class ProxiflyRawFetcher(BaseFetcher):
    """Proxifly Free Proxy List(纯文本列表) https://proxifly.dev/

    仓库 proxies/protocols/ 下按协议提供 http / socks4 / socks5 的 data.txt,
    每行形如 "http://ip:port" / "socks4://ip:port" / "socks5://ip:port"。
    """

    name = "proxifly_raw"
    url = "https://proxifly.dev/"
    enabled = True

    # 采集顺序: HTTP -> SOCKS5 -> SOCKS4。
    # 同一 ip:port 在多个列表出现时按先到先得: HTTP 保持原有类型(去 scheme),
    # 同时出现在 socks4/socks5 时优先保留能力更全的 SOCKS5。
    urls = [
        (None, "https://raw.githubusercontent.com/proxifly/free-proxy-list/"
               "main/proxies/protocols/http/data.txt"),
        ("socks5", "https://raw.githubusercontent.com/proxifly/free-proxy-list/"
                   "main/proxies/protocols/socks5/data.txt"),
        ("socks4", "https://raw.githubusercontent.com/proxifly/free-proxy-list/"
                   "main/proxies/protocols/socks4/data.txt"),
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
                logger.error("ProxyFetch - proxifly_raw: %s" % e)


if __name__ == '__main__':
    for proxy in ProxiflyRawFetcher().fetch():
        print(proxy)
