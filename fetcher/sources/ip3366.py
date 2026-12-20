# -*- coding: utf-8 -*-
"""
-------------------------------------------------
   File Name：     ip3366.py
   Description :   云代理代理源
   Author :        JHao
   date：          2026/5/31
-------------------------------------------------
   Change Activity:
                   2026/05/31:
                   2026/12/19: 站点各 stype 均为 HTTP/HTTPS 代理, 无 socks 接口/字段, 保留原有 HTTP 采集
-------------------------------------------------
"""
__author__ = 'JHao'

import re

from fetcher.baseFetcher import BaseFetcher
from util.webRequest import WebRequest


class Ip3366Fetcher(BaseFetcher):
    """云代理 http://www.ip3366.net/"""

    name = "ip3366"
    url = "http://www.ip3366.net/"

    def fetch(self):
        # stype=1 国内高匿、stype=2 国内普通、stype=3 国外代理的列表均为 HTTP/HTTPS 代理,
        # 响应无协议字段且站点无 socks 参数/页面, 仅保留原有 HTTP 采集
        urls = [
            'http://www.ip3366.net/free/?stype=1',
            "http://www.ip3366.net/free/?stype=2",
        ]
        for url in urls:
            r = WebRequest().get(url, timeout=10)
            proxies = re.findall(
                r'<td>(\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3})</td>[\s\S]*?<td>(\d+)</td>',
                r.text)
            for proxy in proxies:
                yield ":".join(proxy)


if __name__ == '__main__':
    for proxy in Ip3366Fetcher().fetch():
        print(proxy)
