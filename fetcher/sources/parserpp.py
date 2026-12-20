# -*- coding: utf-8 -*-
"""
-------------------------------------------------
   File Name：     parserpp.py
   Description :   parserpp代理源
   Author :        JHao
   date：          2026/11/21
-------------------------------------------------
   Change Activity:
                   2026/11/21: 新增 parserpp 代理源
                   2026/12/19: 支持按 protocol/type 字段采集 socks4/socks5 代理
-------------------------------------------------
"""
__author__ = 'JHao'

import json
import re

from fetcher.baseFetcher import BaseFetcher
from handler.logHandler import LogHandler
from util.webRequest import WebRequest

logger = LogHandler("fetcher")


class ParserppFetcher(BaseFetcher):
    """parserpp ip_ports https://github.com/parserpp/ip_ports

    实测: 数据源返回 JSONL(每行一个 JSON 对象, 字段 type/host/port),
    并非任务描述的 {分类名: [...]} 结构, 因此两种格式都兼容。
    type/protocol 字段支持 http/https/socks4/socks5 等值, 按协议类型输出。
    """

    name = "parserpp"
    url = "https://github.com/parserpp/ip_ports"

    enabled = True

    api = "https://raw.githubusercontent.com/parserpp/ip_ports/main/proxyinfo.json"

    @staticmethod
    def _isHttpProxy(item):
        """只保留 http/https 代理; 无协议字段的条目默认保留"""
        protocol = item.get("protocol") or item.get("type") or ""
        if not protocol:
            return True
        return "http" in str(protocol).lower()

    @staticmethod
    def _parseProtocols(protocol):
        """解析 protocol/type 字段为候选类型列表

        无协议字段默认按 HTTP 处理; 按 HTTP -> SOCKS5 -> SOCKS4 排序,
        socks4/sk4/socks4a 归为 socks4, socks5/sk5/socks5h 归为 socks5。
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
            r = WebRequest().get(self.api, timeout=10, retry_time=1)
            items = []
            payload = r.json
            if isinstance(payload, dict) and payload:
                # {分类名: [{host, port, protocol?}, ...]}
                for value in payload.values():
                    if isinstance(value, list):
                        items.extend(value)
                    elif isinstance(value, dict):
                        items.append(value)
            else:
                # 实测为 JSONL, WebRequest().json 解析失败返回 {}, 改为逐行解析
                for line in (r.text or "").splitlines():
                    line = line.strip()
                    if not line:
                        continue
                    try:
                        obj = json.loads(line)
                    except ValueError:
                        continue
                    if isinstance(obj, dict):
                        items.append(obj)

            proxies = []
            for item in items:
                if not isinstance(item, dict):
                    continue
                protocol = item.get("protocol") or item.get("type")
                host = item.get("host") or item.get("ip")
                port = item.get("port")
                if not host or not port:
                    continue
                for proxy_type in self._parseProtocols(protocol):
                    if proxy_type:
                        proxies.append("%s://%s:%s" % (proxy_type, host, port))
                    else:
                        proxies.append("%s:%s" % (host, port))

            for proxy in self.yieldUniqueProxies(proxies):
                yield proxy
        except Exception as e:
            logger.error("ProxyFetch - parserpp: %s" % e)


if __name__ == '__main__':
    for proxy in ParserppFetcher().fetch():
        print(proxy)
