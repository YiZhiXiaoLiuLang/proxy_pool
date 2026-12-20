# -*- coding: utf-8 -*-
"""
-------------------------------------------------
   File Name：     Proxy
   Description :   代理对象类型封装
   Author :        JHao
   date：          2019/7/11
-------------------------------------------------
   Change Activity:
                   2019/7/11: 代理对象类型封装
                   2026/12/19: 新增代理类型 type(http/https/socks4/socks5), 兼容旧 https 属性
                   2026/12/19: 新增 isp 属性(IP 归属信息 国家|省份|城市|ISP)
-------------------------------------------------
"""
__author__ = 'JHao'

import json

from helper.proxyType import (PROXY_TYPE_HTTP, PROXY_TYPE_HTTPS,
                              normalizeType, parseProxyString)


class Proxy(object):

    def __init__(self, proxy, fail_count=0, region="", anonymous="",
                 source="", check_count=0, last_status="", last_time="", https=False,
                 type=None, proxy_type=None, isp=""):
        # 支持 "socks5://ip:port" 形式的候选代理, 存储时去掉 scheme
        scheme_type, proxy = parseProxyString(proxy)
        explicit_type = type if type is not None else proxy_type
        if explicit_type is None:
            explicit_type = scheme_type
        if explicit_type is None:
            explicit_type = PROXY_TYPE_HTTPS if https else PROXY_TYPE_HTTP
        else:
            normalized = normalizeType(explicit_type)
            if normalized is None:
                raise ValueError("unsupported proxy type: %s" % explicit_type)
            explicit_type = normalized
        self._proxy = proxy
        self._type = explicit_type
        self._fail_count = fail_count
        self._region = region
        self._isp = isp
        self._anonymous = anonymous
        self._source = source.split('/')
        self._check_count = check_count
        self._last_status = last_status
        self._last_time = last_time

    @classmethod
    def createFromJson(cls, proxy_json):
        _dict = json.loads(proxy_json)
        proxy_type = normalizeType(_dict.get("type"))
        kwargs = {"type": proxy_type} if proxy_type else {}
        return cls(proxy=_dict.get("proxy", ""),
                   fail_count=_dict.get("fail_count", 0),
                   region=_dict.get("region", ""),
                   isp=_dict.get("isp", ""),
                   anonymous=_dict.get("anonymous", ""),
                   source=_dict.get("source", ""),
                   check_count=_dict.get("check_count", 0),
                   last_status=_dict.get("last_status", ""),
                   last_time=_dict.get("last_time", ""),
                   https=_dict.get("https", False),
                   **kwargs
                   )

    @property
    def proxy(self):
        """ 代理 ip:port """
        return self._proxy

    @property
    def type(self):
        """ 代理类型: http / https / socks4 / socks5 """
        return self._type

    @type.setter
    def type(self, value):
        normalized = normalizeType(value)
        if normalized is None:
            raise ValueError("unsupported proxy type: %s" % value)
        self._type = normalized

    @property
    def proxy_type(self):
        """ type 的别名 """
        return self._type

    @proxy_type.setter
    def proxy_type(self, value):
        self.type = value

    @property
    def fail_count(self):
        """ 检测失败次数 """
        return self._fail_count

    @property
    def region(self):
        """地理位置(国家/城市) """
        return self._region

    @property
    def isp(self):
        """IP 归属信息(国家|省份|城市|ISP) """
        return self._isp

    @property
    def anonymous(self):
        """ 匿名 """
        return self._anonymous

    @property
    def source(self):
        """ 代理来源 """
        return '/'.join(self._source)

    @property
    def check_count(self):
        """ 代理检测次数 """
        return self._check_count

    @property
    def last_status(self):
        """ 最后一次检测结果  True -> 可用; False -> 不可用"""
        return self._last_status

    @property
    def last_time(self):
        """ 最后一次检测时间 """
        return self._last_time

    @property
    def https(self):
        """ 是否支持 https(仅 HTTP/HTTPS 类型; SOCKS 类型为 False) """
        return self._type == PROXY_TYPE_HTTPS

    @property
    def to_dict(self):
        """ 属性字典 """
        return {"proxy": self.proxy,
                "type": self.type,
                "https": self.https,
                "fail_count": self.fail_count,
                "region": self.region,
                "isp": self.isp,
                "anonymous": self.anonymous,
                "source": self.source,
                "check_count": self.check_count,
                "last_status": self.last_status,
                "last_time": self.last_time}

    @property
    def to_json(self):
        """ 属性json格式 """
        return json.dumps(self.to_dict, ensure_ascii=False)

    @fail_count.setter
    def fail_count(self, value):
        self._fail_count = value

    @check_count.setter
    def check_count(self, value):
        self._check_count = value

    @last_status.setter
    def last_status(self, value):
        self._last_status = value

    @last_time.setter
    def last_time(self, value):
        self._last_time = value

    @https.setter
    def https(self, value):
        # 兼容旧调用: 仅 http/https 类型随该布尔切换; socks 类型由 type 决定
        if self._type in (PROXY_TYPE_HTTP, PROXY_TYPE_HTTPS):
            self._type = PROXY_TYPE_HTTPS if value else PROXY_TYPE_HTTP

    @region.setter
    def region(self, value):
        self._region = value

    @isp.setter
    def isp(self, value):
        self._isp = value

    def add_source(self, source_str):
        if source_str:
            self._source.append(source_str)
            self._source = list(set(self._source))
