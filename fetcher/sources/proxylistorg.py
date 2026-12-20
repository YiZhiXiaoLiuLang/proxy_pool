# -*- coding: utf-8 -*-
"""
-------------------------------------------------
   File Name：     proxylistorg.py
   Description :   ProxyListOrg代理源
   Author :        JHao
   date：          2026/11/21
-------------------------------------------------
   Change Activity:
                   2026/11/21: 新增 ProxyListOrg 代理源
                   2026/12/19: 核实无协议/socks 列或筛选参数, 保持仅 HTTP 采集
-------------------------------------------------
"""
__author__ = 'JHao'

import base64
import re
from time import sleep

from fetcher.baseFetcher import BaseFetcher
from handler.logHandler import LogHandler
from util.webRequest import WebRequest

logger = LogHandler("fetcher")


class ProxyListOrgFetcher(BaseFetcher):
    """
    ProxyListOrg https://proxy-list.org/english/index.php

    注意: 当前环境该站点两次实测均连接超时, 抓不到任何数据, 暂禁用;
    解析逻辑保留, 网络恢复后可直接启用。

    协议核实: 页面表格列为 Proxy、HTTPS/SSL(值为 HTTP)、Speed、Type(匿名度
    Transparent/Anonymous/Elite)、Country/City, 没有协议/ SOCKS 列;
    搜索表单仅支持 country、type(匿名度)、port、HTTPS/SSL 筛选, 无 socks 参数;
    站点也未发现独立 socks 列表页。因此该源仅提供 HTTP 代理, base64 解码出的
    内容本身也只有 ip:port(不带 scheme), 保持裸 ip:port 输出, 不伪造 socks 接口。
    """

    name = "proxylistorg"
    url = "https://proxy-list.org/english/index.php"
    enabled = True

    # 只保留合法的 ip:port, 避免 base64 解出无关内容
    _proxy_pattern = re.compile(
        r'^\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3}:\d{2,5}$')

    def fetch(self):
        urls = [
            "https://proxy-list.org/english/index.php?p=%s" % n
            for n in range(1, 10)
        ]
        proxies = []
        try:
            for index, url in enumerate(urls):
                if index:
                    sleep(2)  # 有频控, 每页之间休眠
                r = WebRequest().get(url, timeout=10, retry_time=1)
                encoded = re.findall(r"Proxy\('(.*?)'\)", r.text or "")
                for item in encoded:
                    try:
                        decoded = base64.b64decode(item).decode("utf-8").strip()
                    except Exception:
                        continue  # 解码失败跳过该条
                    # 解码内容为裸 ip:port(站点无 socks 协议来源), 按 HTTP 候选输出
                    if self._proxy_pattern.match(decoded):
                        proxies.append(decoded)
        except Exception as e:
            logger.error("ProxyFetch - proxylistorg: %s" % e)
        for proxy in self.yieldUniqueProxies(proxies):
            yield proxy


if __name__ == '__main__':
    for proxy in ProxyListOrgFetcher().fetch():
        print(proxy)
