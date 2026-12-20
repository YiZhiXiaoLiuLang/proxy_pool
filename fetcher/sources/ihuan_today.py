# -*- coding: utf-8 -*-
"""
-------------------------------------------------
   File Name：     ihuan_today.py
   Description :   小幻代理今日代理代理源
   Author :        JHao
   date：          2026/11/21
-------------------------------------------------
   Change Activity:
                   2026/11/21: 新增小幻代理今日代理源
                   2026/12/19: 识别小时页 @TYPE# 协议标记与行内 socks scheme, 输出 socks4/socks5 候选
-------------------------------------------------
"""
__author__ = 'JHao'

import re

from lxml import etree
import requests

from fetcher.baseFetcher import BaseFetcher
from handler.logHandler import LogHandler
from util.webRequest import WebRequest

logger = LogHandler("fetcher")

_PROXY_PRIORITY = ("http", "socks5", "socks4")

_TEXT_PROXY_RE = re.compile(
    r'(?i)(?:(?<![a-z0-9])(socks4a?|sk4|socks5h?|sk5|https?)://)?'
    r'(?<![\d.])(\d{1,3}(?:\.\d{1,3}){3})(?:\s*:\s*|\s+)(\d{2,5})(?!\d)'
    r'(?:\s*@\s*([a-z0-9]+))?')


def _normalizeProtocol(value):
    """将协议值(含 socks4a/sk4/socks5h/sk5 等别名)规范为 http/socks4/socks5"""
    token = str(value or "").strip().lower()
    if token in ("http", "https"):
        return "http"
    if token in ("socks5", "socks5h", "sk5") or token.startswith("socks5"):
        return "socks5"
    if token in ("socks4", "socks4a", "sk4") or token.startswith("socks4"):
        return "socks4"
    return None


def _normalizeProtocols(text):
    """从表格行文本中识别协议标记, 返回按 http > socks5 > socks4 排序的类型"""
    found = set()
    for token in re.findall(r'[a-z0-9]+', str(text or "").lower()):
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


def _appendTextProxies(buckets, text):
    """解析今日代理小时页文本: 保留 @TYPE# 协议标记与行内 socks scheme"""
    if not text:
        return
    for scheme, ip, port, marker in _TEXT_PROXY_RE.findall(text):
        proxy_type = (_normalizeProtocol(scheme)
                      or _normalizeProtocol(marker)
                      or "http")
        buckets[proxy_type].append(_formatProxy(ip, port, proxy_type))


class IhuanTodayFetcher(BaseFetcher):
    """小幻代理今日代理 https://ip.ihuan.me/today.html

    站点导航/批量提取仅提供 HTTP/HTTPS, 无独立 socks 页面或查询参数;
    今日代理小时页每行带 @TYPE# 协议标记(实测当前均为 @HTTP#),
    响应行若带 socks scheme 或 SOCKS 协议标记则输出对应 socks4/socks5 候选。
    """

    name = "ihuan_today"
    url = "https://ip.ihuan.me/today.html"

    # 实测可拿到数据
    enabled = True

    home_url = "https://ip.ihuan.me/"

    def fetch(self):
        try:
            session = requests.session()
            headers = WebRequest().header
            # 先请求首页拿到 cookie, 再请求今日代理页
            session.get(self.home_url, headers=headers, timeout=10, verify=False)
            res = session.get(self.url, headers=headers, timeout=10, verify=False)
            tree = etree.HTML(res.text) if res.text else None
            if tree is None:
                return

            buckets = {"http": [], "socks5": [], "socks4": []}
            for item in tree.xpath("//table[@class='table table-hover table-bordered']//tr"):
                ip = "".join(item.xpath("./td[1]//text()")).strip()
                port = "".join(item.xpath("./td[2]//text()")).strip()
                if ip and port:
                    # 旧版表格无协议列时按 HTTP; 行内带协议标记时按标记识别
                    row_text = " ".join(
                        "".join(td.xpath(".//text()")) for td in item.xpath("./td"))
                    protocols = _normalizeProtocols(row_text) or ["http"]
                    for proxy_type in protocols:
                        buckets[proxy_type].append(
                            _formatProxy(ip, port, proxy_type))

            if not any(buckets.values()):
                # 新版 today.html 为按小时页面索引, 代理以纯文本列在小时页中
                hrefs = tree.xpath("//div[contains(@class, 'bs-callout')]/a/@href")
                if hrefs:
                    page = session.get(self.home_url.rstrip("/") + hrefs[0],
                                       headers=headers, timeout=10, verify=False)
                    _appendTextProxies(buckets, page.text)

            # 输出顺序: HTTP -> SOCKS5 -> SOCKS4, 同一 ip:port 先到先得
            proxies = buckets["http"] + buckets["socks5"] + buckets["socks4"]
            for proxy in self.yieldUniqueProxies(proxies):
                yield proxy
        except Exception as e:
            logger.error("ProxyFetch - ihuan_today: %s" % e)


if __name__ == '__main__':
    for proxy in IhuanTodayFetcher().fetch():
        print(proxy)
