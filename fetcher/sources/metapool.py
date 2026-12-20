# -*- coding: utf-8 -*-
"""
-------------------------------------------------
   File Name：     metapool.py
   Description :   MetaPool聚合代理源
   Author :        JHao
   date：          2026/11/21
-------------------------------------------------
   Change Activity:
                   2026/11/21: 新增 MetaPool 聚合代理源
                   2026/12/19: 解析 /all/ 的 type/protocol 字段与行内 scheme, 输出 socks4/socks5 候选
-------------------------------------------------
"""
__author__ = 'JHao'

import re

from fetcher.baseFetcher import BaseFetcher
from handler.logHandler import LogHandler
from util.webRequest import WebRequest

logger = LogHandler("fetcher")

_PROXY_PRIORITY = ("http", "socks5", "socks4")

_TEXT_PROXY_RE = re.compile(
    r'(?i)(?:(?<![a-z0-9])(socks4a?|sk4|socks5h?|sk5|https?)://)?'
    r'(?<![\d.])(\d{1,3}(?:\.\d{1,3}){3})(?:\s*:\s*|\s+)(\d{2,5})(?!\d)')


def _normalizeProtocols(value):
    """解析协议字段(字符串/列表, 支持 sk4/sk5/socks4a/socks5h 等别名)"""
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


def _normalizeProtocol(value):
    """将单个 scheme 规范为 http/socks4/socks5"""
    protocols = _normalizeProtocols(value)
    return protocols[0] if protocols else None


def _formatProxy(host_port, proxy_type):
    if proxy_type == "socks5":
        return "socks5://%s" % host_port
    if proxy_type == "socks4":
        return "socks4://%s" % host_port
    return host_port


def _splitProxy(raw_proxy):
    """拆分代理串行内 scheme, 返回 (规范类型或 None, 去掉 scheme 的 host:port)"""
    text = str(raw_proxy or "").strip()
    if "://" not in text:
        return None, text
    scheme, rest = text.split("://", 1)
    return _normalizeProtocol(scheme), rest.strip()


def _appendTextProxies(buckets, text):
    """文本兜底: 保留行内 socks scheme, 裸 ip:port 归为 HTTP"""
    if not text:
        return
    for scheme, ip, port in _TEXT_PROXY_RE.findall(text):
        proxy_type = _normalizeProtocol(scheme) or "http"
        host_port = "%s:%s" % (ip, port)
        buckets[proxy_type].append(_formatProxy(host_port, proxy_type))


class MetaPoolFetcher(BaseFetcher):
    """MetaPool 聚合接口(抓取其他代理池 /all/)

    目标池 /all/ 返回 JSON 列表, 条目 proxy 为 ip:port, 类型由 type 字段
    (新版 http/https/socks4/socks5) 或旧版 https 布尔标示; 兼容 proxy 自带
    scheme 以及 protocol/proxy_type 字段别名。输出顺序 HTTP -> SOCKS5 -> SOCKS4。
    """

    name = "metapool"
    url = "https://github.com/jhao104/proxy_pool"

    # 聚合类源, 抓取其他代理池, 来源不可控, 默认关闭避免循环抓取
    enabled = True

    target_urls = (
        "http://42.192.20.108:5000/all/",
        "http://117.72.44.211:5010/all/",
        "http://124.221.144.122:5010/all/",
        "http://119.45.214.228:5010/all/",
        "http://106.52.214.84:5010/all/",
        "http://152.69.217.58:5010/all/",
        "http://47.116.207.92:5010/all/",
    )

    @staticmethod
    def _appendItem(item, buckets):
        """从 /all/ JSON 条目提取候选, 兼容 scheme 与 type/protocol 字段"""
        raw_proxy = str(item.get("proxy") or "").strip()
        if not raw_proxy and item.get("ip") and item.get("port"):
            raw_proxy = "%s:%s" % (item["ip"], item["port"])
        if not raw_proxy:
            return

        scheme_type, host_port = _splitProxy(raw_proxy)
        if scheme_type and host_port:
            # 行内 scheme 优先; http/https 统一输出裸 ip:port
            buckets[scheme_type].append(_formatProxy(host_port, scheme_type))
            return
        if "://" in raw_proxy:
            # 无法识别的 scheme 保持原样, 避免丢弃
            buckets["http"].append(raw_proxy)
            return
        if not host_port:
            return

        protocols = _normalizeProtocols(item.get("type"))
        if not protocols:
            protocols = _normalizeProtocols(item.get("proxy_type"))
        if not protocols:
            protocols = _normalizeProtocols(item.get("protocol"))
        if not protocols:
            # 旧版池无 type 字段, 仅有 https 布尔: 输出裸 HTTP 候选, 验证后升级
            protocols = ["http"]
        for proxy_type in protocols:
            buckets[proxy_type].append(_formatProxy(host_port, proxy_type))

    def fetch(self):
        """逐个聚合接口抓取, 单个失败不影响其他"""
        buckets = {"http": [], "socks5": [], "socks4": []}
        for url in self.target_urls:
            try:
                r = WebRequest().get(url, timeout=10, retry_time=1)
                payload = r.json
                if isinstance(payload, list):
                    for each in payload:
                        if not isinstance(each, dict):
                            continue
                        self._appendItem(each, buckets)
                else:
                    # 非标准 JSON 响应时退化为文本提取
                    _appendTextProxies(buckets, r.text)
            except Exception as e:
                logger.error("ProxyFetch - metapool: %s" % e)

        proxies = buckets["http"] + buckets["socks5"] + buckets["socks4"]
        for proxy in self.yieldUniqueProxies(proxies):
            yield proxy


if __name__ == '__main__':
    for proxy in MetaPoolFetcher().fetch():
        print(proxy)
