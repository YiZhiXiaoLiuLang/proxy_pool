# -*- coding: utf-8 -*-
"""
-------------------------------------------------
   File Name：     ip89_web.py
   Description :   89免费代理批量提取代理源
   Author :        JHao
   date：          2026/11/21
-------------------------------------------------
   Change Activity:
                   2026/11/21: 新增 89免费代理批量提取源
                   2026/12/19: 核实站点无 socks 页面/协议字段, 文本解析兼容行内 socks scheme, 保持仅 HTTP 采集
-------------------------------------------------
"""
__author__ = 'JHao'

import re

from fetcher.baseFetcher import BaseFetcher
from handler.logHandler import LogHandler
from util.webRequest import WebRequest

logger = LogHandler("fetcher")

_TEXT_PROXY_RE = re.compile(
    r'(?i)(?:(?<![a-z0-9])(socks4a?|sk4|socks5h?|sk5)://)?'
    r'(?<![\d.])(\d{1,3}(?:\.\d{1,3}){3})(?:\s*:\s*|\s+)(\d{2,5})(?!\d)')


def _normalizeProtocol(value):
    """将 scheme 规范为 socks4/socks5; 其他 scheme 返回 None"""
    token = str(value or "").strip().lower()
    if token in ("socks5", "socks5h", "sk5") or token.startswith("socks5"):
        return "socks5"
    if token in ("socks4", "socks4a", "sk4") or token.startswith("socks4"):
        return "socks4"
    return None


def _parseTextProxies(text):
    """解析文本 ip:port, 行内自带 socks scheme 时保留对应 socks 类型"""
    if not text:
        return []
    buckets = {"http": [], "socks5": [], "socks4": []}
    for scheme, ip, port in _TEXT_PROXY_RE.findall(text):
        proxy_type = _normalizeProtocol(scheme) or "http"
        host_port = "%s:%s" % (ip, port)
        if proxy_type == "http":
            buckets["http"].append(host_port)
        else:
            buckets[proxy_type].append("%s://%s" % (proxy_type, host_port))
    return buckets["http"] + buckets["socks5"] + buckets["socks4"]


class Ip89WebFetcher(BaseFetcher):
    """89免费代理批量提取 https://www.89ip.cn/

    实测 tqdl.html 仅返回混着广告 HTML 的纯文本 ip:port 列表, 无协议列/标记;
    提取表单只有数量/地区/端口/运营商筛选(无 protocol/type 参数), 站点导航与
    统计也只有 Http/Https 两类, 无独立 socks 页面, 因此保持仅 HTTP 采集;
    若响应文本行自带 socks scheme, 则按 scheme 保留输出。
    """

    name = "ip89_web"
    url = "https://www.89ip.cn/"

    # 实测可拿到数据
    enabled = True

    api = "https://www.89ip.cn/tqdl.html"

    headers = {
        "Accept": ("text/html,application/xhtml+xml,application/xml;q=0.9,"
                   "image/avif,image/webp,image/apng,*/*;q=0.8,"
                   "application/signed-exchange;v=b3;q=0.7"),
        "Referer": "https://www.89ip.cn/ti.html",
        "User-Agent": ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                       "AppleWebKit/537.36 (KHTML, like Gecko) "
                       "Chrome/123.0.0.0 Safari/537.36"),
    }

    params = {
        "num": "9999",
        "address": "",
        "kill_address": "",
        "port": "",
        "kill_port": "",
        "isp": "",
    }

    def fetch(self):
        try:
            r = WebRequest().get(self.api, header=self.headers,
                                 params=self.params, timeout=10, retry_time=1)
            # 响应是混着广告 HTML 的纯文本 ip:port 列表, 无协议列/标记;
            # 仅当行内自带 socks scheme 时才输出对应 socks 候选
            proxies = _parseTextProxies(r.text)
            for proxy in self.yieldUniqueProxies(proxies):
                yield proxy
        except Exception as e:
            logger.error("ProxyFetch - ip89_web: %s" % e)


if __name__ == '__main__':
    for proxy in Ip89WebFetcher().fetch():
        print(proxy)
