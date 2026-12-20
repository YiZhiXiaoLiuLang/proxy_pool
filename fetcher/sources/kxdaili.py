# -*- coding: utf-8 -*-
"""
-------------------------------------------------
   File Name：     kxdaili.py
   Description :   开心代理代理源
   Author :        JHao
   date：          2026/5/31
-------------------------------------------------
   Change Activity:
                   2026/05/31:
                   2026/12/19: 免费列表仅 HTTP 代理(Socks5 为付费产品), 保留原有 HTTP 采集
-------------------------------------------------
"""
__author__ = 'JHao'

from fetcher.baseFetcher import BaseFetcher
from util.webRequest import WebRequest


class KxdailiFetcher(BaseFetcher):
    """开心代理 http://www.kxdaili.com/"""

    name = "kxdaili"
    url = "http://www.kxdaili.com/dailiip.html"

    def fetch(self):
        # 免费页面 dailiip.html / dailiip/2/1.html 仅提供 HTTP 代理,
        # Socks5 为付费产品(Socks5ActiveProxy.html), 无免费 socks 页面/字段
        target_urls = [
            "http://www.kxdaili.com/dailiip.html",
            "http://www.kxdaili.com/dailiip/2/1.html",
        ]
        for url in target_urls:
            tree = WebRequest().get(url).tree
            for tr in tree.xpath("//table[@class='active']//tr")[1:]:
                ip = "".join(tr.xpath('./td[1]/text()')).strip()
                port = "".join(tr.xpath('./td[2]/text()')).strip()
                yield "%s:%s" % (ip, port)


if __name__ == '__main__':
    for proxy in KxdailiFetcher().fetch():
        print(proxy)
