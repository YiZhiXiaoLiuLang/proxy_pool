# -*- coding: utf-8 -*-
"""
-------------------------------------------------
   File Name：     freeproxylistsnet.py
   Description :   FreeProxyListsNet代理源
   Author :        JHao
   date：          2026/11/21
-------------------------------------------------
   Change Activity:
                   2026/11/21: 新增 freeproxylistsnet 代理源
                   2026/12/19: 按表格协议列识别 socks4/socks5, 文本兜底保留 scheme
-------------------------------------------------
"""
__author__ = 'JHao'

import re
from urllib import parse

from fetcher.baseFetcher import BaseFetcher
from handler.logHandler import LogHandler
from util.webRequest import WebRequest

logger = LogHandler("fetcher")

_IP_RE = re.compile(r'\d{1,3}(?:\.\d{1,3}){3}')
_PORT_RE = re.compile(r'^\d{2,5}$')
_PROTOCOL_PRIORITY = ("http", "socks5", "socks4")
_TEXT_PROXY_RE = re.compile(
    r'(?i)(?:(?<![a-z0-9])(socks4a?|sk4|socks5h?|sk5)://)?'
    r'(?<![\d.])(\d{1,3}(?:\.\d{1,3}){3})(?:\s*:\s*|\s+)(\d{2,5})(?!\d)')


def _normalizeProtocols(value, default=""):
    """解析协议字段, 返回按 http > socks5 > socks4 排序的类型列表"""
    if isinstance(value, (list, tuple, set)):
        text = " ".join(str(v) for v in value)
    else:
        text = str(value or "")
    tokens = re.findall(r'[a-z0-9]+', text.lower())
    found = set()
    for token in tokens:
        if token in ("http", "https"):
            found.add("http")
        elif token == "sk5" or token.startswith("socks5"):
            found.add("socks5")
        elif token == "sk4" or token.startswith("socks4"):
            found.add("socks4")
    if not found and default:
        found.add(default)
    return [proxy_type for proxy_type in _PROTOCOL_PRIORITY if proxy_type in found]


def _formatProxy(host, port, proxy_type):
    host_port = "%s:%s" % (host, port)
    if proxy_type == "socks5":
        return "socks5://%s" % host_port
    if proxy_type == "socks4":
        return "socks4://%s" % host_port
    return host_port


def _appendCandidates(buckets, host, port, protocols, default=""):
    """按类型分桶收集: 同一 ip:port 先 HTTP 后 SOCKS5 再 SOCKS4"""
    for proxy_type in _normalizeProtocols(protocols, default):
        buckets[proxy_type].append(_formatProxy(host, port, proxy_type))


def _appendTextCandidates(buckets, text, skip_keys=None):
    """文本兜底: 解析 ip:port, 行内带 socks scheme 时保留 scheme"""
    if not text:
        return
    for scheme, ip, port in _TEXT_PROXY_RE.findall(text):
        host_port = "%s:%s" % (ip, port)
        if skip_keys and host_port in skip_keys:
            continue
        scheme = (scheme or "").lower()
        if scheme.startswith("socks4") or scheme == "sk4":
            buckets["socks4"].append("socks4://%s" % host_port)
        elif scheme.startswith("socks5") or scheme == "sk5":
            buckets["socks5"].append("socks5://%s" % host_port)
        else:
            buckets["http"].append(host_port)


class FreeProxyListsNetFetcher(BaseFetcher):
    """
    FreeProxyLists https://www.freeproxylists.net/zh/

    实测结论: 指定 URL 返回 404(页面标题 "404 Error - Not Found"),
    站点接口已变更, 故保留完整解析逻辑。Wayback 归档页面(2020/2023)
    的协议筛选 pr 仅有 HTTP/HTTPS 选项, 无 socks 筛选或独立 socks 页面,
    因此不额外请求 socks 参数; 行内类型列若出现 SOCKS4/SOCKS5 则按 scheme 输出。
    """

    name = "freeproxylistsnet"
    url = "https://www.freeproxylists.net/zh/"
    enabled = True

    def fetch(self):
        target_url = ("https://www.freeproxylists.net/zh/"
                      "?c=CN&pt=&pr=&a%5B%5D=0&a%5B%5D=1&a%5B%5D=2&u=50")
        try:
            r = WebRequest().get(target_url, timeout=10, retry_time=1)
            tree = r.tree
            buckets = {"http": [], "socks5": [], "socks4": []}
            found = False

            if tree is not None:
                rows = tree.xpath("//tr[@class='Odd'] | //tr[@class='Even']")
                for tr in rows:
                    # 第一列 script 中 IP 被 URL 编码, 先 unquote 再提取
                    raw = "".join(tr.xpath("./td[1]//text()")).strip()
                    match = _IP_RE.search(parse.unquote(raw))
                    ip = match.group(0) if match else None
                    port = "".join(tr.xpath("./td[2]//text()")).strip()
                    if not ip or not port or not _PORT_RE.match(port):
                        continue
                    # td[3] 为协议(HTTP/HTTPS/SOCKS4/SOCKS5), 无识别值时按 HTTP 兼容
                    proxy_type = " ".join(tr.xpath("./td[3]//text()")).strip()
                    _appendCandidates(buckets, ip, port, proxy_type, "http")
                    found = True

            # 兜底: 表格无数据时从文本提取, 保留行内 socks scheme
            if not found:
                _appendTextCandidates(buckets, r.text)

            proxies = buckets["http"] + buckets["socks5"] + buckets["socks4"]
            for proxy in self.yieldUniqueProxies(proxies):
                yield proxy
        except Exception as e:
            logger.error("ProxyFetch - %s: %s" % (self.name, e))


if __name__ == '__main__':
    for proxy in FreeProxyListsNetFetcher().fetch():
        print(proxy)
