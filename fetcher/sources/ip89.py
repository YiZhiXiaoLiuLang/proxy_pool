# -*- coding: utf-8 -*-
"""
-------------------------------------------------
   File Name：     ip89.py
   Description :   89免费代理代理源
   Author :        JHao
   date：          2026/5/31
-------------------------------------------------
   Change Activity:
                   2026/05/31:
                   2026/08/30: 改用 api.89ip.cn 批量提取接口(原 index_1.html 静态页数据停更, 录取时间停在数月前)
                   2026/12/19: 接口只返回 HTTP/HTTPS 代理(protocol/type 参数无效), 保留 HTTP 采集并兼容行内 socks scheme
-------------------------------------------------
"""
__author__ = 'JHao'

import re

from fetcher.baseFetcher import BaseFetcher
from util.webRequest import WebRequest

_TEXT_PROXY_RE = re.compile(
    r'(?i)(?:(?<![a-z0-9])(socks4a?|sk4|socks5h?|sk5)://)?'
    r'(?<![\d.])(\d{1,3}(?:\.\d{1,3}){3})(?:\s*:\s*|\s+)(\d{2,5})(?!\d)')


def _parseTextProxies(text):
    """解析文本中的 ip:port, 若行内自带 socks scheme 则保留输出"""
    if not text:
        return []
    proxies = []
    for scheme, ip, port in _TEXT_PROXY_RE.findall(text):
        host_port = "%s:%s" % (ip, port)
        scheme = scheme.lower()
        if scheme.startswith("socks4") or scheme == "sk4":
            proxies.append("socks4://%s" % host_port)
        elif scheme.startswith("socks5") or scheme == "sk5":
            proxies.append("socks5://%s" % host_port)
        else:
            proxies.append(host_port)
    return proxies


class Ip89Fetcher(BaseFetcher):
    """89免费代理 https://www.89ip.cn/"""

    name = "ip89"
    url = "https://www.89ip.cn/"

    def fetch(self):
        # 批量提取接口: 响应是混着广告 HTML 的纯文本 ip:port 列表;
        # 接口仅支持 HTTP/HTTPS 代理(protocol/type 参数被忽略), 无 socks 采集接口/字段
        r = WebRequest().get(
            "http://api.89ip.cn/tqdl.html?api=1&num=6000&port=&address=&isp=", timeout=10)
        proxies = _parseTextProxies(r.text)
        yield from self.yieldUniqueProxies(proxies)


if __name__ == '__main__':
    for proxy in Ip89Fetcher().fetch():
        print(proxy)
