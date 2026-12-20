# -*- coding: utf-8 -*-
"""
-------------------------------------------------
   File Name：     goubanjia.py
   Description :   狗搬家代理源
   Author :        JHao
   date：          2026/11/21
-------------------------------------------------
   Change Activity:
                   2026/11/21: 新增 狗搬家 代理源
                   2026/12/19: 增加 socks5/socks4 独立页面采集, 按类型列输出 socks scheme
-------------------------------------------------
"""
__author__ = 'JHao'

import html
import re

from fetcher.baseFetcher import BaseFetcher
from handler.logHandler import LogHandler
from util.webRequest import WebRequest

logger = LogHandler("fetcher")

IP_PATTERN = re.compile(r'^\d{1,3}(?:\.\d{1,3}){3}$')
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


def _appendCandidates(buckets, host, port, protocols, default="http"):
    """按类型分桶收集: 同一 ip:port 先 HTTP 后 SOCKS5 再 SOCKS4"""
    for proxy_type in _normalizeProtocols(protocols, default):
        buckets[proxy_type].append(_formatProxy(host, port, proxy_type))


def _appendTextCandidates(buckets, text, default_type="http"):
    """文本兜底: 解析 ip:port, 行内 scheme 优先, 否则使用页面默认类型"""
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


class GoubanjiaFetcher(BaseFetcher):
    """狗搬家 http://www.goubanjia.com/（页面 404，默认禁用）

    归档核实(2017): 站点提供独立 /free/type/socks5/index.shtml 与
    /free/type/socks4/index.shtml 页面, 类型列直接标明 socks4/socks5;
    端口 span 的 class 只编码端口(如 FICEA -> 7280), 协议由页面/类型列决定。
    """

    name = "goubanjia"
    url = "http://www.goubanjia.com/"
    enabled = True

    # 采集顺序: HTTP -> SOCKS5 -> SOCKS4。
    # 同一 ip:port 同时出现在多个列表时, 按 HTTP > SOCKS5 > SOCKS4 输出。
    urls = [
        (None, "http://www.goubanjia.com/"),
        ("socks5", "http://www.goubanjia.com/free/type/socks5/index.shtml"),
        ("socks4", "http://www.goubanjia.com/free/type/socks4/index.shtml"),
    ]

    def fetch(self):
        buckets = {"http": [], "socks5": [], "socks4": []}
        # 此网站会插入 display:none 的干扰数字, 需过滤
        xpath_str = (".//*[not(contains(@style, 'display: none'))"
                     " and not(contains(@style, 'display:none'))"
                     " and not(contains(@class, 'port'))]/text()")
        for default_type, url in self.urls:
            try:
                r = WebRequest().get(url, timeout=10, retry_time=1)
                text = r.text or ""
                tree = r.tree
                found = False
                if tree is not None:
                    # 按行解析, 以便读取除 ip 单元格外其它单元格中的类型列
                    for tr in tree.xpath('//tr[.//td[@class="ip"]]'):
                        tds = tr.xpath('./td[@class="ip"]')
                        proxy = self._parse_td(tds[0], xpath_str)
                        if not proxy:
                            continue
                        host, port = proxy.rsplit(':', 1)
                        protocol_parts = []
                        for td in tr.xpath('./td'):
                            class_tokens = (td.get('class') or '').split()
                            if 'ip' in class_tokens:
                                continue
                            protocol_parts.append(
                                ' '.join(td.xpath('.//text()')))
                        _appendCandidates(
                            buckets, host, port, " ".join(protocol_parts),
                            default_type or "http")
                        found = True
                    # 兼容没有 tr 包裹的简化结构
                    if not found:
                        for td in tree.xpath('//td[@class="ip"]'):
                            proxy = self._parse_td(td, xpath_str)
                            if not proxy:
                                continue
                            host, port = proxy.rsplit(':', 1)
                            _appendCandidates(
                                buckets, host, port, "",
                                default_type or "http")
                            found = True
                # IP 常被 span 混淆, 解析失败时从文本兜底(保留行内 scheme)
                if not found:
                    _appendTextCandidates(
                        buckets, text, default_type or "http")
            except Exception as e:
                # 单个页面失败不影响其它页面(包括已采集的 HTTP 结果)
                logger.error("ProxyFetch - goubanjia: %s" % e)
        proxies = buckets["http"] + buckets["socks5"] + buckets["socks4"]
        for proxy in self.yieldUniqueProxies(proxies):
            yield proxy

    @staticmethod
    def _parse_td(td, xpath_str):
        """解析单个 td.ip: 拼接 IP 文本, 端口由 class 字母编码解码"""
        try:
            ip_addr = ''.join(td.xpath(xpath_str))
            ip_addr = re.sub(r'\s+', '', ip_addr).rstrip(':')
            if not IP_PATTERN.match(ip_addr):
                return None
            classnames = td.xpath(".//span[contains(@class, 'port')]/attribute::class")
            if not classnames:
                return None
            port_code = classnames[0].replace('port', '', 1).strip()
            port_sum = 0
            for char in port_code:
                port_sum = port_sum * 10 + (ord(char) - ord('A'))
            proxy = "%s:%d" % (ip_addr, port_sum // 8)
            return proxy if _is_valid_proxy(proxy) else None
        except Exception as e:
            logger.error("ProxyFetch - goubanjia: %s" % e)
            return None


if __name__ == '__main__':
    for proxy in GoubanjiaFetcher().fetch():
        print(proxy)
