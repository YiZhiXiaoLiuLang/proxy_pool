# -*- coding: utf-8 -*-
"""
-------------------------------------------------
   File Name：     proxyelite.py
   Description :   ProxyElite代理源
   Author :        JHao
   date：          2026/11/21
-------------------------------------------------
   Change Activity:
                   2026/11/21: 新增 proxyelite 代理源
                   2026/12/19: 解析 data-protos 多协议并输出 socks4/socks5 候选
-------------------------------------------------
"""
__author__ = 'JHao'

import re

from lxml import etree

from fetcher.baseFetcher import BaseFetcher
from handler.logHandler import LogHandler
from util.webRequest import WebRequest

logger = LogHandler("fetcher")

_AJAX_URL = "https://proxyelite.info/wp-admin/admin-ajax.php"
_NONCE_RE = re.compile(r'"nonce":"([^"]+)"')
_IP_PORT_RE = re.compile(r'^(\d{1,3}(?:\.\d{1,3}){3}):(\d{2,5})$')
_PROTOCOL_PRIORITY = ("http", "socks5", "socks4")


def _normalizeProtocols(value, default=""):
    """解析协议字段(字符串/列表), 返回按 http > socks5 > socks4 排序的类型列表"""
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


def _parseRows(tree):
    """解析 fpb 表格行, 按 data-protos 输出 HTTP/SOCKS5/SOCKS4 候选

    每行内按 HTTP -> SOCKS5 -> SOCKS4 排序: 同一 ip:port 多协议时
    先输出原有 HTTP 裸地址, socks 同时存在时优先能力更全的 SOCKS5。
    """
    proxies = []
    if tree is None:
        return proxies
    buckets = {"http": [], "socks5": [], "socks4": []}
    for tr in tree.xpath("//tr[@data-ix]"):
        # data-protos 形如 "HTTP|SOCKS4|SOCKS5", 可组合多个协议
        protocols = tr.get("data-protos") or ""
        ips = tr.xpath(".//*[@data-ip]/@data-ip")
        ports = tr.xpath(".//*[@data-port]/@data-port")
        if not ips or not ports:
            continue
        ip = ips[0].strip()
        port = ports[0].strip()
        if not _IP_PORT_RE.match("%s:%s" % (ip, port)):
            continue
        for proxy_type in _normalizeProtocols(protocols):
            buckets[proxy_type].append(_formatProxy(ip, port, proxy_type))
    return buckets["http"] + buckets["socks5"] + buckets["socks4"]


def _parseRowsFromHtml(html):
    """解析 AJAX 返回的 rows 片段"""
    if not html:
        return []
    try:
        return _parseRows(etree.HTML(html))
    except Exception:
        return []


class ProxyEliteFetcher(BaseFetcher):
    """
    ProxyElite https://proxyelite.info/free-proxy-list/

    实测结论: 首页返回 200 且包含可解析代理行(可用); 先从首页提取 nonce,
    再 POST admin-ajax.php 的 proxylister_load_more 接口(当前返回空 rows),
    因此以首页服务端渲染的表格为准, POST 结果作为补充。
    """

    name = "proxyelite"
    url = "https://proxyelite.info/free-proxy-list/"
    enabled = True

    def fetch(self):
        request = WebRequest()
        proxies = []
        try:
            r = request.get(self.url, timeout=10, retry_time=1)
            tree = r.tree
            proxies.extend(_parseRows(tree))

            # 新版站点 nonce 需从首页获取; 接口不可用时忽略
            match = _NONCE_RE.search(r.text or "")
            if match:
                data = {
                    'action': 'proxylister_load_more',
                    'nonce': match.group(1),
                    'page': '1',
                    'atts[downloads]': 'true',
                }
                try:
                    resp = request.post(_AJAX_URL, data=data,
                                        timeout=10, retry_time=1)
                    payload = resp.json
                    rows = ''
                    if isinstance(payload, dict):
                        rows = (payload.get('data') or {}).get('rows') or ''
                    proxies.extend(_parseRowsFromHtml(rows))
                except Exception as e:
                    logger.error("ProxyFetch - %s: %s" % (self.name, e))
        except Exception as e:
            logger.error("ProxyFetch - %s: %s" % (self.name, e))

        for proxy in self.yieldUniqueProxies(proxies):
            yield proxy


if __name__ == '__main__':
    for proxy in ProxyEliteFetcher().fetch():
        print(proxy)
