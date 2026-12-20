# -*- coding: utf-8 -*-
"""
-------------------------------------------------
   File Name：     webanetlabs.py
   Description :   Webanetlabs代理源
   Author :        JHao
   date：          2026/11/21
-------------------------------------------------
   Change Activity:
                   2026/11/21: 新增 Webanetlabs 代理源
                   2026/12/19: 增加 /publ/30 的 "Socks 4 и Socks 5" 段落采集
-------------------------------------------------
"""
__author__ = 'JHao'

import html
import re

from fetcher.baseFetcher import BaseFetcher
from handler.logHandler import LogHandler
from util.webRequest import WebRequest

logger = LogHandler("fetcher")

IP_PORT_PATTERN = re.compile(r'^\d{1,3}(?:\.\d{1,3}){3}:\d{2,5}$')

TABLE_PROXY_PATTERN = re.compile(
    r'<td.*?>[\s\S]*?(\d{1,3}(?:\.\d{1,3}){3})[\s\S]*?</td>[\s\S]*?'
    r'<td.*?>[\s\S]*?(\d{2,5})[\s\S]*?</td>')

_PROTOCOL_PRIORITY = ("http", "socks5", "socks4")

_TEXT_PROXY_RE = re.compile(
    r'(?i)(?:(?<![a-z0-9])(socks4a?|sk4|socks5h?|sk5|https?)://)?'
    r'(?<![\d.])(\d{1,3}(?:\.\d{1,3}){3})(?:\s*:\s*|\s+)(\d{2,5})(?!\d)')

# 识别文章内的粗体/标题段落, 如 <strong>Socks 4 и Socks 5</strong>
_HEADING_RE = re.compile(
    r'<(strong|b|h[1-6])\b[^>]*>([\s\S]*?)</\1>', re.I)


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
    # 兼容 "Socks 4 и Socks 5" / "Socks4/Socks5" 等写法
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
    """从文本(可含 HTML)提取 ip:port; 行内 scheme 优先, 否则使用默认类型"""
    if not text:
        return
    plain = html.unescape(re.sub(r'<[^>]+>', ' ', text))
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


class WebanetlabsFetcher(BaseFetcher):
    """Webanetlabs http://webanetlabs.net/publ/24（列表最后更新于 2023 年, 数据可能陈旧）

    实测 /publ/30 分类的文章分两段: 前半段为 HTTP 列表, 后半段标题为
    "Socks 4 и Socks 5", 后接不区分版本的 socks4/socks5 共用列表。
    该源已有 /publ/24 负责 HTTP; 这里额外采集 /publ/30 的 socks 段落,
    对标题同时声明 Socks4/Socks5 且条目无单条类型时, 同一 ip:port 同时输出
    socks5:// 与 socks4:// (优先 socks5), 最终顺序 HTTP > SOCKS5 > SOCKS4。
    """

    name = "webanetlabs"
    url = "http://webanetlabs.net/publ/24"
    socks_url = "http://webanetlabs.net/publ/30"
    enabled = True

    def _parseHttpPage(self, text, buckets):
        """解析 HTTP 列表页: 优先文本提取(保留行内 scheme), 表格兜底"""
        before = sum(len(v) for v in buckets.values())
        _appendTextCandidates(buckets, text, "http")
        if sum(len(v) for v in buckets.values()) == before:
            for ip, port in TABLE_PROXY_PATTERN.findall(text or ""):
                proxy = "%s:%s" % (ip, port)
                if _is_valid_proxy(proxy):
                    buckets["http"].append(proxy)

    def _parseSocksPage(self, text, buckets):
        """解析分类页中每个 "Socks 4 и Socks 5" 标题后的 socks 列表"""
        text = text or ""
        headings = list(_HEADING_RE.finditer(text))
        parsed = False
        for index, match in enumerate(headings):
            heading_text = html.unescape(
                re.sub(r'<[^>]+>', ' ', match.group(2)))
            protocols = _normalizeProtocols(heading_text)
            socks_protocols = [
                p for p in protocols if p in ("socks4", "socks5")]
            if not socks_protocols:
                continue
            # 段落截取到下一个标题/新文章标题前, 避免把同页 HTTP 段落误当 socks
            end = headings[index + 1].start() if index + 1 < len(headings) \
                else len(text)
            article = re.search(
                r'<div\b[^>]*class=["\'][^"\']*eTitle[^"\']*["\']',
                text[match.end():], re.I)
            if article:
                end = min(end, match.end() + article.start())
            chunk = text[match.end():end]
            before = sum(len(v) for v in buckets.values())
            _appendTextCandidates(buckets, chunk, socks_protocols)
            if sum(len(v) for v in buckets.values()) > before:
                parsed = True
        if not parsed:
            # 兼容简化响应(无标题): 独立 socks 页按 socks5 解析
            _appendTextCandidates(buckets, text, "socks5")

    def fetch(self):
        buckets = {"http": [], "socks5": [], "socks4": []}
        try:
            r = WebRequest().get(self.url, timeout=10, retry_time=1)
            self._parseHttpPage(r.text or "", buckets)
        except Exception as e:
            logger.error("ProxyFetch - webanetlabs: %s" % e)
        # socks 列表页独立请求/容错, 失败不影响已有 HTTP 结果
        try:
            r = WebRequest().get(self.socks_url, timeout=10, retry_time=1)
            self._parseSocksPage(r.text or "", buckets)
        except Exception as e:
            logger.error("ProxyFetch - webanetlabs socks: %s" % e)
        proxies = buckets["http"] + buckets["socks5"] + buckets["socks4"]
        for proxy in self.yieldUniqueProxies(proxies):
            yield proxy


if __name__ == '__main__':
    for proxy in WebanetlabsFetcher().fetch():
        print(proxy)
