# -*- coding: utf-8 -*-
"""
-------------------------------------------------
   File Name：     poolaggr.py
   Description :   公共代理池聚合源
   Author :        JHao
   date：          2026/11/22
-------------------------------------------------
   Change Activity:
                   2026/11/22: 新增 12 个公共代理池的 /all/ 聚合源
                   2026/11/22: 聚合源抓取间隔调整为 6 小时
                   2026/12/19: 复核 12 个聚合源均只有 HTTP/HTTPS 接口与字段,
                               无独立 socks 列表; 补充 protocol/type 字段及带
                               scheme 文本的 socks4/socks5 识别
-------------------------------------------------
"""
__author__ = 'JHao'

import re

from fetcher.baseFetcher import BaseFetcher
from handler.logHandler import LogHandler
from util.webRequest import WebRequest

logger = LogHandler("fetcher")

PROXY_PATTERN = re.compile(r'^\d{1,3}(?:\.\d{1,3}){3}:\d{2,5}$')

# 输出顺序: HTTP -> SOCKS5 -> SOCKS4。
# 同一 ip:port 多协议并存时由 fetch.py 的先到先得规则决定入池类型:
# HTTP 保持原有裸 ip:port 优先, socks4/socks5 同时存在时优先能力更全的 SOCKS5。
_PROTOCOL_PRIORITY = ("http", "socks5", "socks4")

# 单条代理字符串: 可带 scheme(支持 socks4/sk4/socks4a、socks5/sk5/socks5h、http/https)
_PROXY_ENTRY_PATTERN = re.compile(
    r'(?i)^(?:(?P<scheme>socks4a?|sk4|socks5h?|sk5|https?)://)?\s*'
    r'(?P<proxy>\d{1,3}(?:\.\d{1,3}){3}:\d{2,5})\s*$')

# 文本兜底: 逐段提取 ip:port, 行内带 scheme 时保留其协议类型
_TEXT_PROXY_PATTERN = re.compile(
    r'(?i)(?:(?<![a-z0-9])(?P<scheme>socks4a?|sk4|socks5h?|sk5|https?)://)?'
    r'(?<![\d.])(?P<ip>\d{1,3}(?:\.\d{1,3}){3})(?:\s*:\s*|\s+)'
    r'(?P<port>\d{2,5})(?!\d)')

# 聚合条目的协议字段名(不同版本的代理池可能使用其中任意一个)
_PROTOCOL_FIELDS = ("type", "proxy_type", "protocol", "protocols", "scheme")


def _normalizeProtocols(value, default=""):
    """解析协议字段(字符串/列表), 返回按 HTTP -> SOCKS5 -> SOCKS4 排序的类型列表

    socks4/sk4/socks4a 归为 socks4, socks5/sk5/socks5h 归为 socks5,
    http/https 归为 http; 无法识别且指定 default 时回退 default。
    """
    if isinstance(value, (list, tuple, set)):
        text = " ".join(str(item) for item in value)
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
        found.update(_normalizeProtocols(default))
    return [proxy_type for proxy_type in _PROTOCOL_PRIORITY
            if proxy_type in found]


def _formatProxy(host_port, proxy_type):
    """按规范类型格式化代理字符串: HTTP 为裸 ip:port, socks 带 scheme"""
    if proxy_type == "socks5":
        return "socks5://%s" % host_port
    if proxy_type == "socks4":
        return "socks4://%s" % host_port
    return host_port


class _PoolAggrBase(BaseFetcher):
    """公共代理池 /all/ 聚合基类, 每个子类对应一个池

    实测(2026/12/19) 复核全部 12 个聚合池: 根路径接口清单均只支持
    type=http/https, /all/ 返回条目字段只有 https(或 http/https 布尔值),
    无 protocol/type 字段; /socks4/ /socks5/ /all/socks4/ /all/socks5/ /
    sk4/ /sk5/ 等均返回 404, ?type=socks4/socks5 也不生效, 没有独立
    socks 列表或 socks 查询参数。因此不额外请求不存在的 socks 接口,
    保持原有 HTTP 抓取行为; 若响应条目新增 protocol/type 字段或文本行
    自带 socks scheme, 仍会按规范输出 socks4:// / socks5:// 候选。
    """

    name = ""
    url = ""
    endpoint = ""

    enabled = True
    # 聚合源更新频率不高, 6 小时抓一次, 避免频繁请求他人服务
    interval = 6 * 60 * 60

    def fetch(self):
        try:
            r = WebRequest().get(self.endpoint, timeout=10, retry_time=1)
            proxies = self._extractProxies(r)
            for proxy in self.yieldUniqueProxies(proxies):
                yield proxy
        except Exception as e:
            logger.error("ProxyFetch - %s: %s" % (self.name, e))

    def _parseProxyEntry(self, raw_proxy):
        """拆分单条代理的 scheme 与 ip:port, 返回 (scheme_type, host_port)"""
        match = _PROXY_ENTRY_PATTERN.match(str(raw_proxy or "").strip())
        if not match:
            return None, None
        scheme = match.group("scheme") or ""
        scheme_type = None
        if scheme:
            protocols = _normalizeProtocols(scheme)
            if protocols:
                scheme_type = protocols[0]
        return scheme_type, match.group("proxy")

    def _getItemProtocols(self, item, scheme_type):
        """取条目协议字段对应类型; 无协议字段时沿用代理自带 scheme 或默认 HTTP"""
        for key in _PROTOCOL_FIELDS:
            value = item.get(key)
            if value in (None, "", [], ()):
                continue
            protocols = _normalizeProtocols(value)
            if protocols:
                return protocols
        if scheme_type:
            return _normalizeProtocols(scheme_type)
        return ["http"]

    def _addItemProxies(self, buckets, item):
        """解析 JSON 代理条目, 将候选按类型放入对应桶"""
        proxy = item.get("proxy")
        if not proxy and item.get("ip") and item.get("port"):
            proxy = "%s:%s" % (item["ip"], item["port"])
        proxy = str(proxy or "").strip()
        if not proxy:
            return
        scheme_type, host_port = self._parseProxyEntry(proxy)
        if not host_port:
            return
        for proxy_type in self._getItemProtocols(item, scheme_type):
            buckets[proxy_type].append(_formatProxy(host_port, proxy_type))

    def _addTextProxies(self, buckets, text, default_type="http"):
        """从文本提取代理并放入对应桶; 行内带 scheme 时按 scheme 识别, 否则默认 HTTP"""
        if not text:
            return
        for match in _TEXT_PROXY_PATTERN.finditer(text):
            host_port = "%s:%s" % (match.group("ip"), match.group("port"))
            scheme = match.group("scheme") or ""
            # 带 scheme 时按 scheme 归类型(http/https 归 http 输出裸地址),
            # 无 scheme 的纯文本行保持原有 HTTP 行为
            protocols = _normalizeProtocols(scheme or default_type or "http")
            for proxy_type in protocols:
                buckets[proxy_type].append(_formatProxy(host_port, proxy_type))

    def _extractProxies(self, response):
        """兼容 list[dict] / dict{proxies,data,result} / 纯文本

        响应条目若带 type/protocol/protocols 字段或 proxy 自带 scheme,
        按协议输出 socks4:// / socks5:// 候选; 否则保持原有裸 ip:port。
        输出按 HTTP -> SOCKS5 -> SOCKS4 排序: 同一 ip:port 多协议并存时
        先到先得, HTTP 优先保持原有类型, socks 同时存在时优先 SOCKS5。
        """
        payload = response.json
        items = []
        if isinstance(payload, list):
            items = payload
        elif isinstance(payload, dict):
            for key in ("proxies", "data", "result"):
                if isinstance(payload.get(key), list):
                    items = payload[key]
                    break

        buckets = {"http": [], "socks5": [], "socks4": []}
        for item in items:
            if isinstance(item, str):
                self._addTextProxies(buckets, item)
                continue
            if not isinstance(item, dict):
                continue
            # 池内已标记失效的条目不取, 减少无效验证
            if item.get("last_status") is False:
                continue
            self._addItemProxies(buckets, item)

        if not any(buckets.values()):
            self._addTextProxies(buckets, response.text or "")
        return buckets["http"] + buckets["socks5"] + buckets["socks4"]


class PoolAggrAli39105Fetcher(_PoolAggrBase):
    """阿里云 39.105.98.233:5009"""

    name = "poolaggr_ali_39_105"
    url = "http://39.105.98.233:5009"
    endpoint = url + "/all/"


class PoolAggrTencent182Fetcher(_PoolAggrBase):
    """腾讯云 182.254.172.218:5010"""

    name = "poolaggr_tencent_182_254"
    url = "http://182.254.172.218:5010"
    endpoint = url + "/all/"


class PoolAggrTencentHk43Fetcher(_PoolAggrBase):
    """腾讯云(HK) 43.154.125.140:5010"""

    name = "poolaggr_tencent_hk_43_154"
    url = "http://43.154.125.140:5010"
    endpoint = url + "/all/"


class PoolAggrAli47120Fetcher(_PoolAggrBase):
    """阿里云 47.120.7.67:5010"""

    name = "poolaggr_ali_47_120"
    url = "http://47.120.7.67:5010"
    endpoint = url + "/all/"


class PoolAggrLinode172Fetcher(_PoolAggrBase):
    """Akamai/Linode 172.104.79.56:5050"""

    name = "poolaggr_linode_172_104"
    url = "http://172.104.79.56:5050"
    endpoint = url + "/all/"


class PoolAggrAli12079Fetcher(_PoolAggrBase):
    """阿里云 120.79.73.8:5010"""

    name = "poolaggr_ali_120_79"
    url = "http://120.79.73.8:5010"
    endpoint = url + "/all/"


class PoolAggrAli47102Fetcher(_PoolAggrBase):
    """阿里云 47.102.218.41:5010"""

    name = "poolaggr_ali_47_102"
    url = "http://47.102.218.41:5010"
    endpoint = url + "/all/"


class PoolAggrHostPapa180Fetcher(_PoolAggrBase):
    """HostPapa 172.245.180.249:5010"""

    name = "poolaggr_hostpapa_172_245_180"
    url = "http://172.245.180.249:5010"
    endpoint = url + "/all/"


class PoolAggrHostPapa240Fetcher(_PoolAggrBase):
    """HostPapa 172.245.240.207:5010

    实测连接超时, 默认关闭; 站点恢复后可直接启用。
    """

    name = "poolaggr_hostpapa_172_245_240"
    url = "http://172.245.240.207:5010"
    endpoint = url + "/all/"
    enabled = False


class PoolAggrAli47106Fetcher(_PoolAggrBase):
    """阿里云 47.106.153.111:5010"""

    name = "poolaggr_ali_47_106"
    url = "http://47.106.153.111:5010"
    endpoint = url + "/all/"


class PoolAggrPsychz108Fetcher(_PoolAggrBase):
    """Psychz 108.181.20.225:5010"""

    name = "poolaggr_psychz_108_181"
    url = "http://108.181.20.225:5010"
    endpoint = url + "/all/"


class PoolAggrTelecom120Fetcher(_PoolAggrBase):
    """电信 120.132.146.118:25010"""

    name = "poolaggr_telecom_120_132"
    url = "http://120.132.146.118:25010"
    endpoint = url + "/all/"


if __name__ == '__main__':
    for cls in (
        PoolAggrAli39105Fetcher, PoolAggrTencent182Fetcher,
        PoolAggrTencentHk43Fetcher, PoolAggrAli47120Fetcher,
        PoolAggrLinode172Fetcher, PoolAggrAli12079Fetcher,
        PoolAggrAli47102Fetcher, PoolAggrHostPapa180Fetcher,
        PoolAggrHostPapa240Fetcher, PoolAggrAli47106Fetcher,
        PoolAggrPsychz108Fetcher, PoolAggrTelecom120Fetcher,
    ):
        for proxy in cls().fetch():
            print("%s %s" % (cls.name, proxy))
