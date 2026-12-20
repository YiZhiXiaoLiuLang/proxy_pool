# -*- coding: utf-8 -*-
"""
-------------------------------------------------
   File Name：     daili66.py
   Description :   66代理
   Author :        JHao
   date：          2026/06/08
-------------------------------------------------
   Change Activity:
                   2026/06/08:
                   2026/12/19: 接口仅返回 ip/port 且已停放, 无 socks 协议字段或接口, 保留原有 HTTP 采集
-------------------------------------------------
"""
__author__ = 'JHao'

from fetcher.baseFetcher import BaseFetcher
from handler.logHandler import LogHandler
from util.webRequest import WebRequest

logger = LogHandler("fetcher")

class DaiLi66Fetcher(BaseFetcher):
    """66代理 https://www.66daili.com"""

    name = "daili66"
    url = "https://www.66daili.com"

    enabled = True

    def fetch(self):
        # 接口数据仅有 ip/port 字段, 无协议字段与独立 socks 接口, 仅输出 HTTP 候选;
        # 若 ip 字段自带 scheme 则原样保留
        url = "http://api.66daili.com/?format=json"
        r = WebRequest().get(url, timeout=10)
        try:
            for each in r.json.get("data", []):
                yield "%s:%s" % (each["ip"], each["port"])
        except Exception as e:
            logger.error("ProxyFetch - daili66: %s" % e)



if __name__ == '__main__':
    for proxy in DaiLi66Fetcher().fetch():
        print(proxy)
