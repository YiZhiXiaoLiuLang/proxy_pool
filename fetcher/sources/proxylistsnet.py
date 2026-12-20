# -*- coding: utf-8 -*-
"""
-------------------------------------------------
   File Name：     proxylistsnet.py
   Description :   Proxylists代理源
   Author :        JHao
   date：          2026/11/21
-------------------------------------------------
   Change Activity:
                   2026/11/21: 新增 Proxylists 代理源
                   2026/12/19: 解析表格 Type 列 Socks4/Socks5 并补充 RSS(prx:type) 采集, 输出 socks 候选
-------------------------------------------------
"""
__author__ = 'JHao'

import re

from fetcher.baseFetcher import BaseFetcher
from handler.logHandler import LogHandler
from util.webRequest import WebRequest

logger = LogHandler("fetcher")

_PROTOCOL_PRIORITY = ("http", "socks5", "socks4")

_TEXT_PROXY_RE = re.compile(
    r'(?i)(?:(?<![a-z0-9])(socks4a?|sk4|socks5h?|sk5|https?)(?:://|[ \t]+))?'
    r'(?<![\d.])(\d{1,3}(?:\.\d{1,3}){3})(?:\s*:\s*|\s+)(\d{2,5})(?!\d)')


def _isValidProxy(ip, port):
    """校验 IPv4 与端口范围, 过滤表格中误匹配的数字"""
    try:
        octets = [int(part) for part in ip.split(".")]
        port = int(port)
    except (TypeError, ValueError):
        return False
    return (len(octets) == 4 and all(0 <= octet <= 255 for octet in octets)
            and 0 < port <= 65535)


def _normalizeProtocols(value, default=""):
    """解析协议字段(字符串/列表), 返回按 http > socks5 > socks4 排序的类型列表"""
    if isinstance(value, (list, tuple, set)):
        text = " ".join(str(v) for v in value)
    else:
        text = str(value or "")
    lowered = text.lower()
    found = set()
    if re.search(r'(?<![a-z0-9])(?:socks5h?|sk5)(?![a-z0-9])', lowered):
        found.add("socks5")
    if re.search(r'(?<![a-z0-9])(?:socks4a?|sk4)(?![a-z0-9])', lowered):
        found.add("socks4")
    # 组合写法: socks4/5、socks4+5、SOCKS(H)_4+5 等同时支持 4 和 5
    combo_match = re.search(
        r'(?i)socks(?:\([a-z]\))?[\s_+&/,;-]*([45])'
        r'[\s_+&/,;-]*(?:socks(?:\([a-z]\))?[\s_+&/,;-]*)?([45])',
        lowered)
    if combo_match and combo_match.group(1) != combo_match.group(2):
        found.update(("socks4", "socks5"))
    # 仅标 SOCKS 未写版本时按同时支持 socks4/socks5 处理
    if not found and re.search(r'(?<![a-z0-9])socks(?![a-z0-9])', lowered):
        found.update(("socks4", "socks5"))
    if re.search(r'(?<![a-z0-9])https?(?![a-z0-9])', lowered):
        found.add("http")
    if not found and default:
        found.add(default)
    return [proxy_type for proxy_type in _PROTOCOL_PRIORITY
            if proxy_type in found]


def _formatProxy(host, port, proxy_type):
    host_port = "%s:%s" % (host, port)
    if proxy_type == "socks5":
        return "socks5://%s" % host_port
    if proxy_type == "socks4":
        return "socks4://%s" % host_port
    return host_port


def _appendCandidates(buckets, host, port, protocols, default=""):
    """按类型分桶收集候选: 同一 ip:port 先 HTTP 后 SOCKS5 再 SOCKS4"""
    for proxy_type in _normalizeProtocols(protocols, default):
        buckets[proxy_type].append(_formatProxy(host, port, proxy_type))


def _bareProxy(proxy):
    """去掉 scheme, 用于判断文本兜底是否重复解析表格内容"""
    if "://" in proxy:
        return proxy.split("://", 1)[1]
    return proxy


def _appendRaw(buckets, proxy):
    """把已经带 scheme 的候选放入对应分桶"""
    if proxy.startswith("socks5://"):
        buckets["socks5"].append(proxy)
    elif proxy.startswith("socks4://"):
        buckets["socks4"].append(proxy)
    else:
        buckets["http"].append(proxy)


def _parseTableBuckets(text, default_type="http"):
    """解析表格: 每行取 IP/端口, 并按 Type 协议列(含 Socks4/Socks5)分类"""
    buckets = {"http": [], "socks5": [], "socks4": []}
    if not text:
        return buckets
    for row in re.findall(r'<tr\b[^>]*>([\s\S]*?)</tr>', text, re.I):
        raw_cells = re.findall(r'<t[dh]\b[^>]*>([\s\S]*?)</t[dh]>', row, re.I)
        cells = []
        for cell in raw_cells:
            plain = re.sub(r'<[^>]+>', ' ', cell)
            cells.append(re.sub(r'\s+', ' ', plain).strip())
        for index, plain in enumerate(cells):
            ip_match = re.search(
                r'(?<![\d.])(\d{1,3}(?:\.\d{1,3}){3})(?![\d.])', plain)
            if not ip_match:
                continue
            ip = ip_match.group(1)
            port = None
            port_match = re.search(r':\s*(\d{2,5})(?!\d)', plain)
            if port_match:
                port = port_match.group(1)
            elif index + 1 < len(cells):
                next_match = re.search(
                    r'(?<!\d)(\d{2,5})(?!\d)', cells[index + 1])
                if next_match:
                    port = next_match.group(1)
            if port and _isValidProxy(ip, port):
                # Type 列可能为 Anonymous/Transparent/Socks4/Socks5 等
                _appendCandidates(buckets, ip, port, " ".join(cells),
                                  default_type)
            break
    return buckets


def _parseTextBuckets(text, default_type="http", skip_keys=None):
    """文本兜底: 裸 ip:port 按页面默认类型, 行内带 scheme 时保留 scheme"""
    buckets = {"http": [], "socks5": [], "socks4": []}
    if not text:
        return buckets
    default_type = default_type or "http"
    for match in _TEXT_PROXY_RE.finditer(text):
        scheme, ip, port = match.group(1), match.group(2), match.group(3)
        if not _isValidProxy(ip, port):
            continue
        host_port = "%s:%s" % (ip, port)
        if skip_keys and host_port in skip_keys:
            continue
        scheme = (scheme or "").lower()
        if scheme.startswith("socks4") or scheme == "sk4":
            buckets["socks4"].append("socks4://%s" % host_port)
        elif scheme.startswith("socks5") or scheme == "sk5":
            buckets["socks5"].append("socks5://%s" % host_port)
        elif scheme:
            buckets["http"].append(host_port)
        else:
            _appendRaw(buckets, _formatProxy(ip, port, default_type))
    return buckets


def _appendXmlBuckets(buckets, text):
    """解析 proxylists.xml 的 <prx:proxy> 条目, prx:type 可为 Socks4/Socks5 等"""
    if not text:
        return
    for block in re.findall(r'<prx:proxy\b[^>]*>([\s\S]*?)</prx:proxy>',
                            text, re.I):
        fields = {}
        for name, value in re.findall(
                r'<prx:(ip|port|type)>\s*([^<]*?)\s*</prx:\1>', block, re.I):
            fields[name.lower()] = value.strip()
        ip = fields.get("ip", "")
        port = fields.get("port", "")
        if not _isValidProxy(ip, port):
            continue
        _appendCandidates(buckets, ip, port, fields.get("type", ""), "http")


class ProxyListsNetFetcher(BaseFetcher):
    """Proxylists http://www.proxylists.net/

    已核实 Wayback 2017 页面与 proxylists.xml: 页面 Type 列及 RSS 的
    prx:type 取值含 Anonymous/Transparent/Distorting/Socks4/Socks5,
    可据此输出 socks4/socks5 候选; 无独立 socks 页面/筛选参数。页面 IP
    由 JS document.write 混淆, 因此主页未发现 socks 时再补采真实 RSS 接口
    http://www.proxylists.net/proxylists.xml; 两者各自独立 try/except,
    RSS 失败不影响主页结果。HTTP 与 SOCKS 同时存在时按 HTTP -> SOCKS5
    -> SOCKS4 输出(同一 ip:port 先到先得)。
    """

    name = "proxylistsnet"
    url = "http://www.proxylists.net/"

    # 实测连接超时, 站点无法访问; 保留原有 HTTP 采集逻辑
    enabled = True

    rss_url = "http://www.proxylists.net/proxylists.xml"

    def fetch(self):
        buckets = {"http": [], "socks5": [], "socks4": []}
        html_socks = False
        try:
            r = WebRequest().get(self.url, timeout=10, retry_time=1)
            text = r.text or ""
            table_buckets = _parseTableBuckets(text)
            table_keys = set()
            for proxy_type in _PROTOCOL_PRIORITY:
                for proxy in table_buckets[proxy_type]:
                    table_keys.add(_bareProxy(proxy))
                    buckets[proxy_type].append(proxy)
            text_buckets = _parseTextBuckets(text, "http", table_keys)
            for proxy_type in _PROTOCOL_PRIORITY:
                buckets[proxy_type].extend(text_buckets[proxy_type])
            html_socks = bool(buckets["socks5"] or buckets["socks4"])
        except Exception as e:
            logger.error("ProxyFetch - proxylistsnet: %s" % e)
        # 主页 Type 列未直接给出 socks 时, 补采真实 RSS 接口(含 Socks4/Socks5)
        if not html_socks:
            try:
                r = WebRequest().get(self.rss_url, timeout=10, retry_time=1)
                _appendXmlBuckets(buckets, r.text or "")
            except Exception as e:
                logger.error("ProxyFetch - proxylistsnet rss: %s" % e)
        proxies = buckets["http"] + buckets["socks5"] + buckets["socks4"]
        for proxy in self.yieldUniqueProxies(proxies):
            yield proxy


if __name__ == '__main__':
    for proxy in ProxyListsNetFetcher().fetch():
        print(proxy)
