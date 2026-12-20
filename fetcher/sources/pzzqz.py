# -*- coding: utf-8 -*-
"""
-------------------------------------------------
   File Name：     pzzqz.py
   Description :   PzzQz代理源
   Author :        JHao
   date：          2026/11/21
-------------------------------------------------
   Change Activity:
                   2026/11/21: 新增 PzzQz 代理源
                   2026/12/19: 补充 socks4/socks5 勾选参数与表格协议列解析
-------------------------------------------------
"""
__author__ = 'JHao'

import re

import requests
from lxml import etree

from fetcher.baseFetcher import BaseFetcher
from handler.logHandler import LogHandler

logger = LogHandler("fetcher")


class PzzqzFetcher(BaseFetcher):
    """PzzQz https://pzzqz.com/

    实测: 域名 pzzqz.com 无法解析(DNS 失败), 站点疑似下线。
    据 Wayback Machine 2021/03/10 归档核实: 首页表单有 http / socks4 / socks5
    勾选项, POST / 返回 proxy_html 表格, 表格第 5 列为 Protocol
    (Http / Socks4 / Socks5 / Socks4,Socks5 等), 据此请求并解析 socks 候选。
    """

    name = "pzzqz"
    url = "https://pzzqz.com/"

    # 实测域名无法解析, 站点已下线
    enabled = True

    api = "https://pzzqz.com/"

    @staticmethod
    def _parseProtocols(protocol):
        """解析表格 Protocol 列(为空时默认 HTTP)

        按 HTTP -> SOCKS5 -> SOCKS4 排序: socks4/sk4/socks4a 归为 socks4,
        socks5/sk5/socks5h 归为 socks5, 同时支持多值时优先能力更全的 SOCKS5。
        """
        if isinstance(protocol, (list, tuple, set)):
            text = " ".join(str(item) for item in protocol)
        else:
            text = str(protocol or "")
        if not text.strip():
            return [None]
        tokens = re.findall(r"[a-z0-9]+", text.lower())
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
        try:
            session = requests.Session()
            index_resp = session.get(self.api, timeout=10)
            token = re.findall(r'X-CSRFToken": "(.*?)"', index_resp.text or "")
            if not token:
                logger.error("ProxyFetch - pzzqz: csrf token not found")
                return

            payload = {"http": "on", "socks4": "on", "socks5": "on",
                       "ping": "3000", "country": "cn", "ports": ""}
            proxy_resp = session.post(
                self.api,
                headers={"X-CSRFToken": token[0]},
                json=payload,
                timeout=10)
            data = proxy_resp.json()

            proxies = []
            tree = etree.HTML(data.get("proxy_html", "") or "")
            if tree is not None:
                for tr in tree.xpath("//tr"):
                    ip = "".join(tr.xpath("./td[1]//text()")).strip()
                    port = "".join(tr.xpath("./td[2]//text()")).strip()
                    protocol = "".join(tr.xpath("./td[5]//text()")).strip()
                    if not ip or not port:
                        continue
                    for proxy_type in self._parseProtocols(protocol):
                        if proxy_type:
                            proxies.append("%s://%s:%s" % (proxy_type, ip, port))
                        else:
                            proxies.append("%s:%s" % (ip, port))

            for proxy in self.yieldUniqueProxies(proxies):
                yield proxy
        except Exception as e:
            logger.error("ProxyFetch - pzzqz: %s" % e)


if __name__ == '__main__':
    for proxy in PzzqzFetcher().fetch():
        print(proxy)
