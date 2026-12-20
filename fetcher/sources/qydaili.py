# -*- coding: utf-8 -*-
"""
-------------------------------------------------
   File Name：     qydaili.py
   Description :   齐云代理(qydaili)代理源
   Author :        JHao
   date：          2026/11/21
-------------------------------------------------
   Change Activity:
                   2026/11/21: 新增 齐云代理(qydaili) 代理源
                   2026/12/19: Wayback 核实无 socks 页面/参数, 保持仅 HTTP 采集
-------------------------------------------------
"""
__author__ = 'JHao'

import re
from time import sleep

from fetcher.baseFetcher import BaseFetcher
from handler.logHandler import LogHandler
from util.webRequest import WebRequest

logger = LogHandler("fetcher")


class QydailiFetcher(BaseFetcher):
    """
    齐云代理 http://www.qydaili.com/free/?action=china&page=1

    注意: 当前环境域名 www.qydaili.com 已无法解析(DNS 失败),
    抓不到任何数据, 暂时禁用; 解析逻辑保留。

    协议核实: Wayback Machine 存档仅收录首页、/free(均提示切换国内网络/仅对境外
    开放 API)、/buy、/doc 等少量地址, 没有任何 socks 列表页; 存档首页标题为
    “高品质Http代理ip供应平台/每天更新最新免费代理ip”, 未出现 socks 字样;
    表格也无协议列。因此该源仅提供 HTTP 代理, 保持裸 ip:port 输出, 不伪造 socks 接口。
    """

    name = "qydaili"
    url = "http://www.qydaili.com/free/?action=china&page=1"
    enabled = True

    def fetch(self):
        urls = [
            "http://www.qydaili.com/free/?action=china&page=%d" % i
            for i in range(1, 3)
        ]
        proxies = []
        try:
            for index, url in enumerate(urls):
                if index:
                    sleep(2)  # 每页之间休眠
                r = WebRequest().get(url, timeout=10, retry_time=1)
                found = re.findall(
                    r'<td.*?>(\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3})</td>[\s\S]*?<td.*?>(\d+)</td>',
                    r.text or "")
                # 站点无 socks 来源, 匹配到的均按 HTTP 候选输出
                proxies.extend(":".join(each) for each in found)
        except Exception as e:
            logger.error("ProxyFetch - qydaili: %s" % e)
        for proxy in self.yieldUniqueProxies(proxies):
            yield proxy


if __name__ == '__main__':
    for proxy in QydailiFetcher().fetch():
        print(proxy)
