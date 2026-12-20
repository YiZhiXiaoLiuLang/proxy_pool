# -*- coding: utf-8 -*-
"""
-------------------------------------------------
   File Name：     proxylistdownload.py
   Description :   Proxy-List.download代理源
   Author :        JHao
   date：          2026/11/21
-------------------------------------------------
   Change Activity:
                   2026/11/21: 新增 Proxy-List.download 代理源
                   2026/12/19: 补充 type=socks5 / type=socks4 接口采集
-------------------------------------------------
"""
__author__ = 'JHao'

import re

from fetcher.baseFetcher import BaseFetcher
from handler.logHandler import LogHandler
from util.webRequest import WebRequest

logger = LogHandler("fetcher")


class ProxyListDownloadFetcher(BaseFetcher):
    """Proxy-List.download https://www.proxy-list.download/

    实测: API 的 type=http / type=socks5 / type=socks4 均返回 200 且为
    纯文本 ip:port 列表(原先 502 已恢复), 分别按协议输出带 scheme 候选。
    """

    name = "proxylistdownload"
    url = "https://www.proxy-list.download/"

    # 实测 API 可用, 当前网络偶有 502 时单个协议失败不影响其他协议
    enabled = True

    api = "https://www.proxy-list.download/api/v1/get?type=http"
    socks5_api = "https://www.proxy-list.download/api/v1/get?type=socks5"
    socks4_api = "https://www.proxy-list.download/api/v1/get?type=socks4"

    # 采集顺序: HTTP -> SOCKS5 -> SOCKS4。
    # 同一 ip:port 在多个列表出现时按先到先得: HTTP 保持原有类型,
    # 同时出现在 socks4/socks5 时优先保留能力更全的 SOCKS5。
    urls = (
        (None, api),
        ("socks5", socks5_api),
        ("socks4", socks4_api),
    )

    _PROXY_PATTERN = re.compile(
        r'(?:(?P<scheme>socks5h|socks5|sk5|socks4a|socks4|sk4|https?)://)?'
        r'(?<![\d.])(?P<ip>\d{1,3}(?:\.\d{1,3}){3})'
        r'(?:\s*:\s*|\s+)(?P<port>\d{2,5})(?!\d)',
        re.IGNORECASE)

    @classmethod
    def _parseTypedProxies(cls, text, default_type=None):
        """按行内 scheme 规范化输出; 裸 ip:port 使用接口默认类型"""
        proxies = []
        if not text:
            return proxies
        for match in cls._PROXY_PATTERN.finditer(text):
            bare = "%s:%s" % (match.group("ip"), match.group("port"))
            scheme = (match.group("scheme") or "").lower()
            if scheme in ("socks4", "sk4", "socks4a"):
                proxy_type = "socks4"
            elif scheme in ("socks5", "sk5", "socks5h"):
                proxy_type = "socks5"
            elif scheme in ("http", "https"):
                proxy_type = None
            else:
                proxy_type = default_type
            if proxy_type in ("socks4", "socks5"):
                proxies.append((bare, "%s://%s" % (proxy_type, bare)))
            else:
                proxies.append((bare, bare))
        return proxies

    def fetch(self):
        seen = set()
        for default_type, url in self.urls:
            try:
                r = WebRequest().get(url, timeout=10, retry_time=1)
                for bare, proxy in self._parseTypedProxies(r.text, default_type):
                    if bare in seen:
                        continue
                    seen.add(bare)
                    yield proxy
            except Exception as e:
                logger.error("ProxyFetch - proxylistdownload: %s" % e)


if __name__ == '__main__':
    for proxy in ProxyListDownloadFetcher().fetch():
        print(proxy)
