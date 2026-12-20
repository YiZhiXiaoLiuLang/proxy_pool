# -*- coding: utf-8 -*-
"""
-------------------------------------------------
   File Name：     proxystatus.py
   Description :   ProxyStatus聚合代理源
   Author :        JHao
   date：          2026/11/21
-------------------------------------------------
   Change Activity:
                   2026/11/21: 新增 ProxyStatus 聚合代理源
                   2026/12/19: 按 protocol 字段识别 HTTP/SOCKS4/SOCKS5, 输出 socks4/socks5 候选
-------------------------------------------------
"""
__author__ = 'JHao'

import re

from fetcher.baseFetcher import BaseFetcher
from handler.logHandler import LogHandler
from util.webRequest import WebRequest

logger = LogHandler("fetcher")

_PROXY_PRIORITY = ("http", "socks5", "socks4")


def _normalizeProtocols(value):
    """解析 protocol 字段(字符串/列表, 支持 sk4/sk5/socks4a/socks5h 等别名)"""
    if isinstance(value, (list, tuple, set)):
        text = " ".join(str(item) for item in value)
    else:
        text = str(value or "")
    found = set()
    for token in re.findall(r'[a-z0-9]+', text.lower()):
        if token in ("http", "https"):
            found.add("http")
        elif token in ("socks5", "socks5h", "sk5") or token.startswith("socks5"):
            found.add("socks5")
        elif token in ("socks4", "socks4a", "sk4") or token.startswith("socks4"):
            found.add("socks4")
    return [proxy_type for proxy_type in _PROXY_PRIORITY if proxy_type in found]


def _formatProxy(ip, port, proxy_type):
    host_port = "%s:%s" % (ip, port)
    if proxy_type == "socks5":
        return "socks5://%s" % host_port
    if proxy_type == "socks4":
        return "socks4://%s" % host_port
    return host_port


class ProxyStatusFetcher(BaseFetcher):
    """ProxyStatus 聚合接口(抓取 ProxyPoolWithUI /proxies_status)

    响应 proxies 列表每项含 protocol(http/https/socks4/socks5) 与 ip/port;
    按 protocol 输出裸 HTTP 或 socks4:// / socks5:// 候选。
    """

    name = "proxystatus"
    url = "https://github.com/jhao104/proxy_pool"

    # 聚合类源, 抓取其他代理池, 来源不可控, 默认关闭避免循环抓取
    enabled = True

    target_urls = (
        "https://106.14.14.210/proxies_status",
        "http://47.243.63.109:5000/proxies_status",
        "http://142.171.31.40:5010/proxies_status",
    )

    def fetch(self):
        """逐个接口抓取, 按 protocol 输出 HTTP/SOCKS4/SOCKS5, 单个失败不影响其他"""
        buckets = {"http": [], "socks5": [], "socks4": []}
        for url in self.target_urls:
            try:
                # IP 直连的 HTTPS 证书通常不匹配, 关闭校验
                r = WebRequest().get(url, timeout=10, retry_time=1, verify=False)
                payload = r.json
                items = payload.get("proxies", []) if isinstance(payload, dict) else []
                for item in items:
                    if not isinstance(item, dict):
                        continue
                    # protocol 字段可能为 http/https/socks4/socks5 或组合值
                    protocols = _normalizeProtocols(item.get("protocol"))
                    ip = item.get("ip", "")
                    port = item.get("port", "")
                    if not protocols or not ip or not port:
                        continue
                    for proxy_type in protocols:
                        buckets[proxy_type].append(
                            _formatProxy(ip, port, proxy_type))
            except Exception as e:
                logger.error("ProxyFetch - proxystatus: %s" % e)

        # 输出顺序: HTTP -> SOCKS5 -> SOCKS4, 同一 ip:port 先到先得
        proxies = buckets["http"] + buckets["socks5"] + buckets["socks4"]
        for proxy in self.yieldUniqueProxies(proxies):
            yield proxy


if __name__ == '__main__':
    for proxy in ProxyStatusFetcher().fetch():
        print(proxy)
