# -*- coding: utf-8 -*-
"""
-------------------------------------------------
   File Name：     docip.py
   Description :   稻壳代理代理源
   Author :        JHao
   date：          2026/5/31
-------------------------------------------------
   Change Activity:
                   2026/05/31:
                   2026/12/19: free.json 仅提供 ip 字段, 无 socks 协议字段或接口, 保留原有 HTTP 采集
-------------------------------------------------
"""
__author__ = 'JHao'

from fetcher.baseFetcher import BaseFetcher
from handler.logHandler import LogHandler
from util.webRequest import WebRequest

logger = LogHandler("fetcher")


class DocipFetcher(BaseFetcher):
    """稻壳代理 https://www.docip.net/"""

    name = "docip"
    url = "https://www.docip.net/"

    def fetch(self):
        # free.json 条目只有 ip 字段(形如 ip:port), 无协议字段, 站点也无 socks 采集接口
        r = WebRequest().get("https://www.docip.net/data/free.json", timeout=10)
        try:
            for each in r.json['data']:
                yield each['ip']
        except Exception as e:
            logger.error("ProxyFetch - docip: %s" % e)


if __name__ == '__main__':
    for proxy in DocipFetcher().fetch():
        print(proxy)
