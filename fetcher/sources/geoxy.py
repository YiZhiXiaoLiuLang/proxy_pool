# -*- coding: utf-8 -*-
"""
-------------------------------------------------
   File Name：     geoxy.py
   Description :   Geoxy代理源
   Author :        JHao
   date：          2026/11/21
-------------------------------------------------
   Change Activity:
                   2026/11/21: 新增 Geoxy 代理源
                   2026/12/19: 支持按 protocols 列表采集 socks4/socks5 代理
-------------------------------------------------
"""
__author__ = 'JHao'

import re
from time import sleep

from fetcher.baseFetcher import BaseFetcher
from handler.logHandler import LogHandler
from util.webRequest import WebRequest

logger = LogHandler("fetcher")


class GeoxyFetcher(BaseFetcher):
    """Geoxy https://geoxy.io/

    实测: 带固定 authorization token 请求返回 200 且含 http/socks4/socks5
    代理数据; protocols 为协议列表, 如 ["http"] / ["socks4"] / ["socks5"]。
    注意 token 可能过期, 过期后接口返回 401/403 或空数据, 需重新抓取 token。
    """

    name = "geoxy"
    url = "https://geoxy.io/"

    enabled = True

    api = "https://geoxy.io/proxies?page=%d&count=50"
    max_page = 16
    request_interval = 1  # 页间隔, 避免触发频控

    headers = {
        'accept': '*/*',
        'accept-language': 'zh-CN,zh;q=0.9,en-US;q=0.8,en;q=0.7',
        'authorization': 'BgPXfhUc8CAhK7wGOqzqz9m77j3sH7',
        'cache-control': 'no-cache',
        'pragma': 'no-cache',
        'priority': 'u=1, i',
        'referer': 'https://geoxy.io/',
        'sec-ch-ua': '"Chromium";v="130", "Google Chrome";v="130", "Not?A_Brand";v="99"',
        'sec-ch-ua-mobile': '?1',
        'sec-ch-ua-platform': '"Android"',
        'sec-fetch-dest': 'empty',
        'sec-fetch-mode': 'cors',
        'sec-fetch-site': 'same-origin',
        'user-agent': ('Mozilla/5.0 (Linux; Android 6.0; Nexus 5 Build/MRA58N) '
                       'AppleWebKit/537.36 (KHTML, like Gecko) '
                       'Chrome/130.0.0.0 Mobile Safari/537.36'),
    }

    @staticmethod
    def _isHttpProxy(protocols):
        """protocols 为列表, 只保留含 http/https 的条目"""
        if not protocols:
            return False
        for protocol in protocols:
            if "http" in str(protocol).lower():
                return True
        return False

    @staticmethod
    def _parseProtocols(protocols):
        """解析 protocols 列表为候选类型列表

        按 HTTP -> SOCKS5 -> SOCKS4 排序: 同一 address 多种协议时,
        HTTP 候选保持原有裸 ip:port 输出, socks4/socks5 同时存在时
        优先能力更全的 SOCKS5。
        """
        if not protocols:
            return []
        if not isinstance(protocols, (list, tuple, set)):
            protocols = [protocols]
        tokens = []
        for protocol in protocols:
            tokens.extend(re.findall(r"[a-z0-9]+", str(protocol).lower()))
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
        seen = set()
        for page in range(1, self.max_page + 1):
            if page > 1:
                sleep(self.request_interval)
            url = self.api % page
            try:
                r = WebRequest().get(
                    url, header=self.headers, verify=False,
                    timeout=10, retry_time=1)
                data = r.json
                if not isinstance(data, list) or not data:
                    # 401/403 或空数据: token 可能已过期
                    logger.error("ProxyFetch - geoxy: page %d empty or unauthorized" % page)
                    break
                for each in data:
                    if not isinstance(each, dict):
                        continue
                    address = each.get("address")
                    if not address:
                        continue
                    for proxy_type in self._parseProtocols(each.get("protocols")):
                        if proxy_type:
                            proxy = "%s://%s" % (proxy_type, address)
                        else:
                            proxy = address
                        if proxy not in seen:
                            seen.add(proxy)
                            yield proxy
            except Exception as e:
                logger.error("ProxyFetch - geoxy: %s" % e)
                break


if __name__ == '__main__':
    for proxy in GeoxyFetcher().fetch():
        print(proxy)
