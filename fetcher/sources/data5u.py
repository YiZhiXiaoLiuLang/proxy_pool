# -*- coding: utf-8 -*-
"""
-------------------------------------------------
   File Name：     data5u.py
   Description :   无忧代理代理源
   Author :        JHao
   date：          2026/11/21
-------------------------------------------------
   Change Activity:
                   2026/11/21: 新增 无忧代理 代理源
                   2026/12/19: 增加 /free/type/socks4 与 /free/type/socks5 页面采集, 解析类型列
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

_PROTOCOL_PRIORITY = ("http", "socks5", "socks4")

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


def _bucketOf(proxy):
    if proxy.startswith("socks5://"):
        return "socks5"
    if proxy.startswith("socks4://"):
        return "socks4"
    return "http"


def _appendTextCandidates(buckets, text, default_type="http"):
    """文本兜底: 解析 ip:port, 行内带 scheme 时保留, 否则使用默认类型"""
    if not text:
        return
    plain = html.unescape(text)
    for match in _TEXT_PROXY_RE.finditer(plain):
        ip, port = match.group(2), match.group(3)
        if not _is_valid_proxy("%s:%s" % (ip, port)):
            continue
        scheme = (match.group(1) or "").lower()
        protocols = _normalizeProtocols(scheme) if scheme else []
        if not protocols:
            protocols = _normalizeProtocols("", default_type or "http")
        for proxy_type in protocols:
            buckets[proxy_type].append(_formatProxy(ip, port, proxy_type))


class Data5uFetcher(BaseFetcher):
    """无忧代理 http://www.data5u.com/（页面全部 404，默认禁用）

    归档核实(2017/2018): 站点提供独立 /free/type/socks4/index.html 与
    /free/type/socks5/index.html 页面, 行内类型列标明 http/https/socks4/socks5;
    端口仍由 class 名编码, 解析逻辑与 HTTP 页面一致。
    """

    name = "data5u"
    url = "http://www.data5u.com/"
    enabled = True

    # 采集顺序: HTTP -> SOCKS5 -> SOCKS4。
    # 同一 ip:port 在多个列表出现时按先到先得: HTTP 保持原有类型,
    # 同时出现在 socks4/socks5 时优先保留能力更全的 SOCKS5。
    urls = [
        (None, "http://www.data5u.com/free/gngn/index.shtml"),
        (None, "http://www.data5u.com/free/gnpt/index.shtml"),
        ("socks5", "http://www.data5u.com/free/type/socks5/index.html"),
        ("socks4", "http://www.data5u.com/free/type/socks4/index.html"),
    ]

    # 端口以 class 名中的字母编码, 字母表对应 0-9
    port_key = 'ABCDEFGHIZ'

    def fetch(self):
        buckets = {"http": [], "socks5": [], "socks4": []}
        for index, (default_type, url) in enumerate(self.urls):
            try:
                r = WebRequest().get(url, timeout=10, retry_time=1)
                text = r.text or ""
                tree = r.tree
                found = False
                if tree is not None:
                    for ul in tree.xpath('//ul[@class="l2"]'):
                        for proxy_type, proxy in self._parse_ulProxies(
                                ul, default_type):
                            buckets[proxy_type].append(proxy)
                            found = True
                if not found:
                    _appendTextCandidates(
                        buckets, text, default_type or "http")
            except Exception as e:
                logger.error("ProxyFetch - data5u: %s" % e)
            if index < len(self.urls) - 1:
                sleep(2)  # 页面之间限速
        proxies = buckets["http"] + buckets["socks5"] + buckets["socks4"]
        for proxy in self.yieldUniqueProxies(proxies):
            yield proxy

    def _parse_ulProxies(self, ul, default_type=None):
        """解析 <ul class="l2">, 返回 [(类型, 代理字符串), ...]"""
        try:
            ip_list = ul.xpath('./span[1]/li/text()')
            classnames = ul.xpath('./span[2]/li/attribute::class')
            if not ip_list or not classnames:
                return []
            ip = ip_list[0].strip()
            tokens = [token for token in classnames[0].split() if token != 'port']
            if not tokens:
                return []
            port_sum = 0
            for char in tokens[0]:
                port_sum = port_sum * 10 + self.port_key.index(char)
            port = port_sum >> 3
            proxy = "%s:%d" % (ip, port)
            if not _is_valid_proxy(proxy):
                return []
            # 类型列(第 4 列)为 http/https/socks4/socks5; 缺失时按页面默认类型
            type_text = " ".join(ul.xpath('.//text()'))
            candidates = []
            for proxy_type in _normalizeProtocols(
                    type_text, default_type or "http"):
                candidates.append(
                    (proxy_type, _formatProxy(ip, port, proxy_type)))
            return candidates
        except Exception as e:
            logger.error("ProxyFetch - data5u: %s" % e)
            return []

    def _parse_ul(self, ul):
        """解析 <ul class="l2"> 中的 ip 与 class 编码端口(兼容旧调用)"""
        candidates = self._parse_ulProxies(ul)
        return candidates[0][1] if candidates else None


if __name__ == '__main__':
    for proxy in Data5uFetcher().fetch():
        print(proxy)
