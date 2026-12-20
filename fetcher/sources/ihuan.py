# -*- coding: utf-8 -*-
"""
-------------------------------------------------
   File Name：     ihuan.py
   Description :   小幻代理代理源
   Author :        JHao
   date：          2026/5/31
-------------------------------------------------
   Change Activity:
                   2026/05/31:
                   2026/12/19: 站点仅提供免费 HTTP 代理, 无 socks 页面/参数/字段, 保留原有 HTTP 采集
-------------------------------------------------
"""
__author__ = 'JHao'

from lxml import etree
import requests

from fetcher.baseFetcher import BaseFetcher
from util.webRequest import WebRequest


class IhuanFetcher(BaseFetcher):
    """小幻代理 https://ip.ihuan.me/"""

    name = "ihuan"
    url = "https://ip.ihuan.me/"
    enabled = True

    def fetch(self):
        # 小幻代理免费页面只提供 HTTP 代理(无 socks 列表、协议字段或查询参数)
        wb = WebRequest()
        session = requests.session()
        headers = wb.header
        session.get(self.url, headers=headers, verify=False) # 必须先请求一起获取cookie
        res = session.get(self.url, headers=headers, verify=False)
        tree = etree.HTML(res.text)
        for item in tree.xpath("//table[@class='table table-hover table-bordered']//tr"):
            ip = "".join(item.xpath("./td[1]//text()")).strip()
            port = "".join(item.xpath("./td[2]//text()")).strip()
            if ip and port:
                yield "%s:%s" % (ip, port)


if __name__ == '__main__':
    for proxy in IhuanFetcher().fetch():
        print(proxy)
