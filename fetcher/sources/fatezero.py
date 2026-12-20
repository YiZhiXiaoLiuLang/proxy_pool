# -*- coding: utf-8 -*-
"""
-------------------------------------------------
   File Name：     fatezero.py
   Description :   FateZero代理源
   Author :        JHao
   date：          2026/11/21
-------------------------------------------------
   Change Activity:
                   2026/11/21: 新增 FateZero 代理源
                   2026/12/19: 核实 API 无 socks 字段/接口, 保持仅 HTTP 并注明依据
-------------------------------------------------
"""
__author__ = 'JHao'

import json

from fetcher.baseFetcher import BaseFetcher
from handler.logHandler import LogHandler
from util.webRequest import WebRequest

logger = LogHandler("fetcher")


class FateZeroFetcher(BaseFetcher):
    """FateZero http://proxylist.fatezero.org/

    实测: 域名 proxylist.fatezero.org 无法解析(DNS 失败), 站点疑似下线,
    解析逻辑保留完整实现。另经 Wayback Machine 归档的 proxy.list(2018-2023
    多份快照)核实, 每条记录的 type 字段仅有 http/https, 无 socks4/socks5 值,
    且站点仅提供 proxy.list 一个接口, 无独立 socks 列表, 因此保持仅采集 HTTP。
    """

    name = "fatezero"
    url = "http://proxylist.fatezero.org/"

    # 实测域名无法解析, 站点已下线
    enabled = True

    api = "http://proxylist.fatezero.org/proxy.list"

    def fetch(self):
        try:
            r = WebRequest().get(self.api, timeout=10, retry_time=1)
            proxies = []
            for line in (r.text or "").splitlines():
                line = line.strip()
                if not line:
                    continue
                try:
                    info = json.loads(line)
                except ValueError:
                    # 空行/坏行跳过
                    continue
                if not isinstance(info, dict):
                    continue
                if info.get("country") != "CN":
                    continue
                host = info.get("host")
                port = info.get("port")
                if host and port:
                    # 归档数据 type 仅 http/https, 无 socks 字段, 保持输出 HTTP
                    proxies.append("%s:%s" % (host, port))

            for proxy in self.yieldUniqueProxies(proxies):
                yield proxy
        except Exception as e:
            logger.error("ProxyFetch - fatezero: %s" % e)


if __name__ == '__main__':
    for proxy in FateZeroFetcher().fetch():
        print(proxy)
