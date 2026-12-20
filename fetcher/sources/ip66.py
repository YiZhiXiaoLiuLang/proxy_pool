# -*- coding: utf-8 -*-
"""
-------------------------------------------------
   File Name：     ip66.py
   Description :   代理66代理源
   Author :        JHao
   date：          2026/11/21
-------------------------------------------------
   Change Activity:
                   2026/11/21: 新增代理66代理源
                   2026/12/19: 注明仅 HTTP 无 socks 接口, 保留响应行内的 socks scheme
-------------------------------------------------
"""
__author__ = 'JHao'

import re

from fetcher.baseFetcher import BaseFetcher
from handler.logHandler import LogHandler
from util.webRequest import WebRequest

logger = LogHandler("fetcher")


class Ip66Fetcher(BaseFetcher):
    """代理66 http://www.66ip.cn/

    实测该站批量提取接口已返回 404, 且首页需要 JS 计算 __jsl_clearance cookie,
    当前默认禁用; 保留解析逻辑, 站点恢复后可直接启用。
    该站仅提供 HTTP 代理, 未发现 socks4/socks5 列表或协议参数, 因此不新增 socks
    请求; 若响应行本身带 socks scheme, 解析时仍会正确保留其类型。
    """

    name = "ip66"
    url = "http://www.66ip.cn/"
    enabled = True

    urls = [
        ("http://www.66ip.cn/mo.php?sxb=&tqsl={}&port=&export=&ktip=&sxa="
         "&submit=%CC%E1++%C8%A1&textarea="),
        ("http://www.66ip.cn/nmtq.php?getnum={}&isp=0&anonymoustype=0&"
         "start=&ports=&export=&ipaddress=&area=0&proxytype=2&api=66ip"),
    ]

    # 兼容响应行形如 "socks5://ip:port" / "socks4a://ip:port" 的情况
    _PROXY_PATTERN = re.compile(
        r'(?:(?P<scheme>socks5h|socks5|sk5|socks4a|socks4|sk4)://)?'
        r'(?<![\d.])(?P<ip>\d{1,3}(?:\.\d{1,3}){3})'
        r'(?:\s*:\s*|\s+)(?P<port>\d{2,5})(?!\d)',
        re.IGNORECASE)

    @classmethod
    def parseProxies(cls, text):
        """提取 ip:port; 带 socks scheme 时规范化为 socks4:// 或 socks5://"""
        if not text:
            return []
        proxies = []
        for match in cls._PROXY_PATTERN.finditer(text):
            proxy = "%s:%s" % (match.group("ip"), match.group("port"))
            scheme = (match.group("scheme") or "").lower()
            if scheme in ("socks4", "sk4", "socks4a"):
                proxy = "socks4://%s" % proxy
            elif scheme in ("socks5", "sk5", "socks5h"):
                proxy = "socks5://%s" % proxy
            proxies.append(proxy)
        return proxies

    def fetch(self, count=100):
        seen = set()
        for url in self.urls:
            try:
                r = WebRequest().get(url.format(count), timeout=10, retry_time=1)
                for proxy in self.parseProxies(r.text):
                    if proxy not in seen:
                        seen.add(proxy)
                        yield proxy
            except Exception as e:
                logger.error("ProxyFetch - ip66: %s" % e)


if __name__ == '__main__':
    for proxy in Ip66Fetcher().fetch():
        print(proxy)
