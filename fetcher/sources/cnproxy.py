# -*- coding: utf-8 -*-
"""
-------------------------------------------------
   File Name：     cnproxy.py
   Description :   CnProxy代理源
   Author :        JHao
   date：          2026/11/21
-------------------------------------------------
   Change Activity:
                   2026/11/21: 新增 cnproxy 代理源
                   2026/12/19: 支持加密数据协议字段与 protocol=socks4/socks5 查询采集 socks 代理
-------------------------------------------------
"""
__author__ = 'JHao'

import base64
import json
import re
from time import sleep

from fetcher.baseFetcher import BaseFetcher
from handler.logHandler import LogHandler
from util.webRequest import WebRequest

logger = LogHandler("fetcher")

# 表格中 IP 与端口相邻, 兼容空白与 td 属性(旧版页面)
_PROXY_RE = re.compile(
    r'<td[^>]*>\s*(\d{1,3}(?:\.\d{1,3}){3})\s*</td>[\s\S]{0,120}?'
    r'<td[^>]*>\s*(\d{2,5})\s*</td>')
_IP_PORT_RE = re.compile(r'^(\d{1,3}(?:\.\d{1,3}){3}):(\d{2,5})$')
_ENCRYPTED_RE = re.compile(
    r'<script[^>]*id=["\']proxy-encrypted["\'][^>]*>([\s\S]*?)</script>')
_KEY_RE = re.compile(
    r'<script[^>]*id=["\']proxy-key["\'][^>]*>([\s\S]*?)</script>')
_PROTOCOL_PRIORITY = ("http", "socks5", "socks4")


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


def _decodeEncryptedRows(html):
    """解码页面内嵌的 proxy-encrypted(异或 + base64 JSON), 返回 rows 列表"""
    if not html:
        return []
    enc_match = _ENCRYPTED_RE.search(html)
    key_match = _KEY_RE.search(html)
    if not enc_match or not key_match:
        return []
    try:
        data = base64.b64decode(enc_match.group(1).strip())
        key = base64.b64decode(key_match.group(1).strip())
        if not key:
            return []
        text = bytes(
            byte ^ key[index % len(key)]
            for index, byte in enumerate(data)
        ).decode('utf-8')
        payload = json.loads(text)
    except Exception:
        return []
    rows = payload.get('rows') if isinstance(payload, dict) else None
    return rows if isinstance(rows, list) else []


def _parsePage(html, default_type, buckets):
    """解析单页: 新版加密 rows 或旧版表格, 按行协议输出候选"""
    found = False
    for row in _decodeEncryptedRows(html):
        if not isinstance(row, dict):
            continue
        endpoint = row.get('endpoint') or ''
        if not endpoint:
            host = row.get('exit_ip') or row.get('ip') or ''
            port = row.get('port') or ''
            if host and port:
                endpoint = "%s:%s" % (host, port)
        match = _IP_PORT_RE.match(str(endpoint).strip())
        if not match:
            continue
        protocol = row.get('protocol') or row.get('type') or ''
        _appendCandidates(
            buckets, match.group(1), match.group(2), protocol, default_type)
        found = True

    # 兼容旧版 <td>ip</td><td>port</td> 表格结构
    if not found and html:
        for ip, port in _PROXY_RE.findall(html):
            _appendCandidates(buckets, ip, port, "", default_type)
            found = True
    return found


class CnProxyFetcher(BaseFetcher):
    """
    墙外 cn-proxy http://cn-proxy.com/

    实测现网已改为 Yii 页面, 列表数据在 proxy-encrypted(异或+base64 JSON)
    中, 行字段含 protocol(HTTP/HTTPS/SOCKS4/SOCKS5), 筛选参数为
    protocol=http/https/socks4/socks5。保留旧页面 / 与 /archives/218 并
    额外请求 protocol=socks5 / protocol=socks4 页面, 各请求独立容错。
    """

    name = "cnproxy"
    url = "http://cn-proxy.com/"
    enabled = True
    request_interval = 2

    def fetch(self):
        tasks = [
            ("http://cn-proxy.com/", "http"),
            ("http://cn-proxy.com/archives/218", "http"),
            ("http://cn-proxy.com/index.php?r=site/index&protocol=socks5",
             "socks5"),
            ("http://cn-proxy.com/index.php?r=site/index&protocol=socks4",
             "socks4"),
        ]
        buckets = {"http": [], "socks5": [], "socks4": []}
        for url, default_type in tasks:
            try:
                r = WebRequest().get(url, timeout=10, retry_time=1)
                _parsePage(r.text or "", default_type, buckets)
            except Exception as e:
                logger.error("ProxyFetch - %s: %s" % (self.name, e))
            sleep(self.request_interval)

        proxies = buckets["http"] + buckets["socks5"] + buckets["socks4"]
        for proxy in self.yieldUniqueProxies(proxies):
            yield proxy


if __name__ == '__main__':
    for proxy in CnProxyFetcher().fetch():
        print(proxy)
