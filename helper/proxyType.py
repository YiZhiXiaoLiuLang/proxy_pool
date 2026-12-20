# -*- coding: utf-8 -*-
"""
-------------------------------------------------
   File Name：     proxyType.py
   Description :   代理类型(HTTP/HTTPS/SOCKS4/SOCKS5)定义与工具
   Author :        JHao
   date：          2026/12/19
-------------------------------------------------
   Change Activity:
                   2026/12/19: 新增代理类型常量、规范化、scheme 映射与过滤辅助
-------------------------------------------------
"""
__author__ = 'JHao'

import json

# 规范类型:
#   http   -> 仅支持 HTTP 的 HTTP 代理
#   https  -> 同时支持 HTTPS 的 HTTP 代理
#   socks4 -> SOCKS4 代理
#   socks5 -> SOCKS5 代理
PROXY_TYPE_HTTP = "http"
PROXY_TYPE_HTTPS = "https"
PROXY_TYPE_SOCKS4 = "socks4"
PROXY_TYPE_SOCKS5 = "socks5"

ALL_PROXY_TYPES = (PROXY_TYPE_HTTP, PROXY_TYPE_HTTPS,
                   PROXY_TYPE_SOCKS4, PROXY_TYPE_SOCKS5)
SOCKS_TYPES = (PROXY_TYPE_SOCKS4, PROXY_TYPE_SOCKS5)

# 调用方显式给了非法类型时使用, 与任何真实类型都不相等, 从而返回空结果
INVALID_PROXY_TYPE = "__invalid__"

# 输入别名 -> 规范类型 (sk4/sk5 为 SOCKS4/SOCKS5 的简写)
_TYPE_ALIASES = {
    "http": PROXY_TYPE_HTTP,
    "https": PROXY_TYPE_HTTPS,
    "socks4": PROXY_TYPE_SOCKS4,
    "sk4": PROXY_TYPE_SOCKS4,
    "socks5": PROXY_TYPE_SOCKS5,
    "sk5": PROXY_TYPE_SOCKS5,
    "socks5h": PROXY_TYPE_SOCKS5,
}


def normalizeType(value, default=None):
    """将类型输入(含别名/大小写)转为规范类型; 无法识别时返回 default"""
    if value is None:
        return default
    key = str(value).strip().lower()
    return _TYPE_ALIASES.get(key, default)


def isSocksType(proxy_type):
    """是否为 SOCKS4/SOCKS5 类型"""
    return normalizeType(proxy_type) in SOCKS_TYPES


def parseProxyString(proxy):
    """
    解析可选的 scheme 前缀, 返回 (候选类型, 纯 host:port 串):
        "socks5://1.2.3.4:1080" -> ("socks5", "1.2.3.4:1080")
        "1.2.3.4:8080"          -> (None, "1.2.3.4:8080")
    无 scheme 或未知 scheme 时类型返回 None, 代理串原样返回。
    """
    text = (proxy or "").strip() if isinstance(proxy, str) else ""
    if "://" in text:
        scheme, rest = text.split("://", 1)
        proxy_type = normalizeType(scheme)
        if proxy_type:
            return proxy_type, rest.strip()
    return None, text


def buildProxiesDict(proxy, proxy_type=PROXY_TYPE_HTTP):
    """
    构造 requests 使用的 proxies 参数。
    HTTP/HTTPS 代理保持原有 http:// 与 https:// 映射;
    SOCKS 代理的 http/https 请求都走 socks4:// 或 socks5://。
    """
    proxy_type = normalizeType(proxy_type, PROXY_TYPE_HTTP)
    if proxy_type == PROXY_TYPE_SOCKS4:
        url = "socks4://%s" % proxy
        return {"http": url, "https": url}
    if proxy_type == PROXY_TYPE_SOCKS5:
        url = "socks5://%s" % proxy
        return {"http": url, "https": url}
    return {"http": "http://%s" % proxy, "https": "https://%s" % proxy}


def proxyTypeFromDict(data):
    """从代理属性字典取类型; 兼容旧数据: 无 type 字段时按 https 布尔推断"""
    if not isinstance(data, dict):
        return None
    proxy_type = normalizeType(data.get("type"))
    if proxy_type:
        return proxy_type
    return PROXY_TYPE_HTTPS if data.get("https") else PROXY_TYPE_HTTP


def proxyTypeFromJson(raw):
    """从存储的 JSON 字符串解析类型; 非法 JSON 返回 None"""
    try:
        data = json.loads(raw)
    except (TypeError, ValueError):
        return None
    return proxyTypeFromDict(data)


def resolveFilterType(https=False, proxy_type=None):
    """
    合并旧的 https 布尔参数与新的 proxy_type 参数:
      - None: 不过滤类型
      - 规范类型字符串: 按该类型过滤
      - INVALID_PROXY_TYPE: 显式传入了非法类型, 应返回空结果
    兼容把类型字符串直接作为第一个参数传入(如 get("socks5"))。
    """
    if proxy_type is not None:
        return normalizeType(proxy_type) or INVALID_PROXY_TYPE
    if isinstance(https, str):
        return normalizeType(https) or INVALID_PROXY_TYPE
    if https:
        return PROXY_TYPE_HTTPS
    return None
