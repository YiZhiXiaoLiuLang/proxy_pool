# -*- coding: utf-8 -*-
"""
-------------------------------------------------
   File Name：     aliveproxy.py
   Description :   AliveProxy代理源
   Author :        JHao
   date：          2026/11/21
-------------------------------------------------
   Change Activity:
                   2026/11/21: 新增 AliveProxy 代理源
                   2026/12/19: 增加 socks4-list / socks5-list 独立页面采集, 输出 socks4:// / socks5://
-------------------------------------------------
"""
__author__ = 'JHao'

import html
import re
from time import sleep

from fetcher.baseFetcher import BaseFetcher
from handler.logHandler import LogHandler
from util.webRequest import WebRequest

logger = LogHandler("fetcher")

IP_PORT_PATTERN = re.compile(r'^\d{1,3}(?:\.\d{1,3}){3}:\d{2,5}$')

TABLE_PROXY_PATTERN = re.compile(
    r'<td.*?>[\s\S]*?(\d{1,3}(?:\.\d{1,3}){3})[\s\S]*?</td>[\s\S]*?'
    r'<td.*?>[\s\S]*?(\d{2,5})[\s\S]*?</td>')

_PROTOCOL_PRIORITY = ("http", "socks5", "socks4")

# 文本中的 ip:port, 行内带 socks4/socks5 scheme 时保留并规范化
_TEXT_PROXY_RE = re.compile(
    r'(?i)(?:(?<![a-z0-9])(socks4a?|sk4|socks5h?|sk5|https?)://)?'
    r'(?<![\d.])(\d{1,3}(?:\.\d{1,3}){3})(?:\s*:\s*|\s+)(\d{2,5})(?!\d)')


def _is_valid_proxy(proxy):
    """校验 ip:port 字符串格式及端口范围"""
    if not IP_PORT_PATTERN.match(proxy):
        return False
    return 0 < int(proxy.rsplit(':', 1)[1]) < 65536


def _normalizeProtocols(value, default=""):
    """解析协议字段(字符串/列表), 返回按 http > socks5 > socks4 排序的类型列表"""
    if isinstance(value, (list, tuple, set)):
        text = " ".join(str(v) for v in value)
    else:
        text = str(value or "")
    # 兼容 "Socks 4" / "Socks 5" 这类带空格的写法
    text = re.sub(r'(?i)(socks)[\s._-]*([45])', r'\1\2', text)
    tokens = re.findall(r'[a-z0-9]+', text.lower())
    found = set()
    for token in tokens:
        if token in ("http", "https"):
            found.add("http")
        elif token in ("socks5", "sk5") or token.startswith("socks5"):
            found.add("socks5")
        elif token in ("socks4", "sk4") or token.startswith("socks4"):
            found.add("socks4")
    if not found and default:
        found.update(_normalizeProtocols(default))
    return [proxy_type for proxy_type in _PROTOCOL_PRIORITY if proxy_type in found]


def _formatProxy(host, port, proxy_type):
    host_port = "%s:%s" % (host, port)
    if proxy_type == "socks5":
        return "socks5://%s" % host_port
    if proxy_type == "socks4":
        return "socks4://%s" % host_port
    return host_port


def _appendTextCandidates(buckets, text, default_type="http"):
    """从文本(可含 HTML)提取 ip:port, 行内 scheme 优先, 否则使用默认类型"""
    if not text:
        return
    plain = re.sub(r'<[^>]+>', ' ', text)
    plain = html.unescape(plain)
    for match in _TEXT_PROXY_RE.finditer(plain):
        ip, port = match.group(2), match.group(3)
        host_port = "%s:%s" % (ip, port)
        if not _is_valid_proxy(host_port):
            continue
        scheme = (match.group(1) or "").lower()
        protocols = _normalizeProtocols(scheme) if scheme else []
        if not protocols:
            protocols = _normalizeProtocols(default_type or "http")
        for proxy_type in protocols:
            buckets[proxy_type].append(_formatProxy(ip, port, proxy_type))


class AliveProxyFetcher(BaseFetcher):
    """AliveProxy http://www.aliveproxy.com/（域名已停放/连接超时，默认禁用）

    归档核实: 站点历史导航提供独立 socks 页面 /socks4-list/ 与 /socks5-list/,
    表格以 "ip:port<br>hostname" 形式列出, 按对应类型输出 socks4:// / socks5://;
    原有 HTTP 列表页保持只解析表格 ip/port 输出裸 ip:port。
    """

    name = "aliveproxy"
    url = "http://www.aliveproxy.com/"
    enabled = True

    urls = [
        "http://www.aliveproxy.com/high-anonymity-proxy-list/",
        "http://www.aliveproxy.com/anonymous-proxy-list/",
        "http://www.aliveproxy.com/fastest-proxies/",
        "http://www.aliveproxy.com/us-proxy-list/",
        "http://www.aliveproxy.com/gb-proxy-list/",
        "http://www.aliveproxy.com/fr-proxy-list/",
        "http://www.aliveproxy.com/de-proxy-list/",
        "http://www.aliveproxy.com/jp-proxy-list/",
        "http://www.aliveproxy.com/ca-proxy-list/",
        "http://www.aliveproxy.com/ru-proxy-list/",
        "http://www.aliveproxy.com/proxy-list-port-80/",
        "http://www.aliveproxy.com/proxy-list-port-81/",
        "http://www.aliveproxy.com/proxy-list-port-3128/",
        "http://www.aliveproxy.com/proxy-list-port-8000/",
        "http://www.aliveproxy.com/proxy-list-port-8080/",
    ]

    # 采集顺序遵循 HTTP -> SOCKS5 -> SOCKS4; 同一 ip:port 输出时也按该顺序
    socks_urls = [
        ("socks5", "http://www.aliveproxy.com/socks5-list/"),
        ("socks4", "http://www.aliveproxy.com/socks4-list/"),
    ]

    def fetch(self):
        buckets = {"http": [], "socks5": [], "socks4": []}
        tasks = [(None, url) for url in self.urls]
        tasks.extend(self.socks_urls)
        for index, (default_type, url) in enumerate(tasks):
            try:
                r = WebRequest().get(url, timeout=10, retry_time=1)
                text = r.text or ""
                if default_type:
                    # 独立 socks 页面: 以文本 ip:port 形式列出
                    _appendTextCandidates(buckets, text, default_type)
                else:
                    before = len(buckets["http"])
                    for ip, port in TABLE_PROXY_PATTERN.findall(text):
                        proxy = "%s:%s" % (ip, port)
                        if _is_valid_proxy(proxy):
                            buckets["http"].append(proxy)
                    if len(buckets["http"]) == before:
                        # 表格结构变化时按文本兜底, 保留行内 socks scheme
                        _appendTextCandidates(buckets, text, "http")
            except Exception as e:
                # 单个 URL 失败不影响其他 URL
                logger.error("ProxyFetch - aliveproxy: %s" % e)
            if index < len(tasks) - 1:
                sleep(2)  # 页面之间限速
        proxies = buckets["http"] + buckets["socks5"] + buckets["socks4"]
        for proxy in self.yieldUniqueProxies(proxies):
            yield proxy


if __name__ == '__main__':
    for proxy in AliveProxyFetcher().fetch():
        print(proxy)
