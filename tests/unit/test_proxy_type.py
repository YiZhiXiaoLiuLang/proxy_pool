# -*- coding: utf-8 -*-
"""
-------------------------------------------------
   File Name：     test_proxy_type.py
   Description :   helper/proxyType.py 单元测试
   Author :        JHao
   date：          2026/12/19
-------------------------------------------------
     Change Activity:
                     2026/12/19: 代理类型定义、别名、scheme 映射与过滤工具测试
-------------------------------------------------
"""
__author__ = 'JHao'

import json
import pytest

from helper.proxyType import (PROXY_TYPE_HTTP, PROXY_TYPE_HTTPS,
                              PROXY_TYPE_SOCKS4, PROXY_TYPE_SOCKS5,
                              ALL_PROXY_TYPES, SOCKS_TYPES, INVALID_PROXY_TYPE,
                              normalizeType, isSocksType, parseProxyString,
                              buildProxiesDict, proxyTypeFromDict,
                              proxyTypeFromJson, resolveFilterType)


class TestNormalizeType:

    @pytest.mark.parametrize("value,expected", [
        ("http", PROXY_TYPE_HTTP),
        ("https", PROXY_TYPE_HTTPS),
        ("socks4", PROXY_TYPE_SOCKS4),
        ("sk4", PROXY_TYPE_SOCKS4),
        ("socks5", PROXY_TYPE_SOCKS5),
        ("sk5", PROXY_TYPE_SOCKS5),
        ("socks5h", PROXY_TYPE_SOCKS5),
        (" SOCKS5 ", PROXY_TYPE_SOCKS5),
        ("SK4", PROXY_TYPE_SOCKS4),
    ])
    def test_normalize_known_types(self, value, expected):
        assert normalizeType(value) == expected

    @pytest.mark.parametrize("value", [None, "", "ftp", "__invalid__"])
    def test_unknown_returns_default(self, value):
        assert normalizeType(value) is None
        assert normalizeType(value, PROXY_TYPE_HTTP) == PROXY_TYPE_HTTP

    def test_is_socks_type(self):
        assert isSocksType(PROXY_TYPE_SOCKS4) is True
        assert isSocksType(PROXY_TYPE_SOCKS5) is True
        assert isSocksType("sk5") is True
        assert isSocksType(PROXY_TYPE_HTTP) is False
        assert isSocksType(None) is False

    def test_constants(self):
        assert ALL_PROXY_TYPES == ("http", "https", "socks4", "socks5")
        assert SOCKS_TYPES == ("socks4", "socks5")
        assert INVALID_PROXY_TYPE not in ALL_PROXY_TYPES


class TestParseProxyString:

    @pytest.mark.parametrize("candidate,expected_type,expected_proxy", [
        ("1.2.3.4:8080", None, "1.2.3.4:8080"),
        (" 1.2.3.4:8080 ", None, "1.2.3.4:8080"),
        ("socks4://1.2.3.4:1080", PROXY_TYPE_SOCKS4, "1.2.3.4:1080"),
        ("socks5://1.2.3.4:1080", PROXY_TYPE_SOCKS5, "1.2.3.4:1080"),
        ("sk4://1.2.3.4:1080", PROXY_TYPE_SOCKS4, "1.2.3.4:1080"),
        ("sk5://1.2.3.4:1080", PROXY_TYPE_SOCKS5, "1.2.3.4:1080"),
        ("socks5h://user:pass@1.2.3.4:1080", PROXY_TYPE_SOCKS5,
         "user:pass@1.2.3.4:1080"),
        ("HTTP://1.2.3.4:8080", PROXY_TYPE_HTTP, "1.2.3.4:8080"),
        ("https://1.2.3.4:443", PROXY_TYPE_HTTPS, "1.2.3.4:443"),
        ("unknown://1.2.3.4:8080", None, "unknown://1.2.3.4:8080"),
        ("", None, ""),
        (None, None, ""),
    ])
    def test_parse(self, candidate, expected_type, expected_proxy):
        assert parseProxyString(candidate) == (expected_type, expected_proxy)


class TestBuildProxiesDict:

    def test_http_type(self):
        assert buildProxiesDict("1.2.3.4:8080") == {
            "http": "http://1.2.3.4:8080",
            "https": "https://1.2.3.4:8080",
        }

    def test_https_type_still_http_proxy(self):
        assert buildProxiesDict("1.2.3.4:8080", PROXY_TYPE_HTTPS) == {
            "http": "http://1.2.3.4:8080",
            "https": "https://1.2.3.4:8080",
        }

    @pytest.mark.parametrize("proxy_type,scheme", [
        (PROXY_TYPE_SOCKS4, "socks4"),
        ("sk4", "socks4"),
        (PROXY_TYPE_SOCKS5, "socks5"),
        ("sk5", "socks5"),
        ("socks5h", "socks5"),
    ])
    def test_socks_types_use_socks_scheme(self, proxy_type, scheme):
        expected = {
            "http": "%s://1.2.3.4:1080" % scheme,
            "https": "%s://1.2.3.4:1080" % scheme,
        }
        assert buildProxiesDict("1.2.3.4:1080", proxy_type) == expected

    def test_unknown_type_falls_back_to_http(self):
        assert buildProxiesDict("1.2.3.4:8080", "ftp") == {
            "http": "http://1.2.3.4:8080",
            "https": "https://1.2.3.4:8080",
        }


class TestProxyTypeFromData:

    def test_dict_explicit_type(self):
        assert proxyTypeFromDict({"type": "sk5", "https": False}) == PROXY_TYPE_SOCKS5

    def test_dict_legacy_https_true(self):
        assert proxyTypeFromDict({"https": True}) == PROXY_TYPE_HTTPS

    def test_dict_legacy_https_false_or_missing(self):
        assert proxyTypeFromDict({"https": False}) == PROXY_TYPE_HTTP
        assert proxyTypeFromDict({}) == PROXY_TYPE_HTTP

    def test_dict_invalid_type_falls_back_to_https_flag(self):
        assert proxyTypeFromDict({"type": "ftp", "https": True}) == PROXY_TYPE_HTTPS
        assert proxyTypeFromDict({"type": "ftp"}) == PROXY_TYPE_HTTP

    def test_dict_non_dict_returns_none(self):
        assert proxyTypeFromDict(None) is None
        assert proxyTypeFromDict([]) is None

    def test_json_typed(self):
        raw = json.dumps({"proxy": "1.2.3.4:1080", "type": "socks4", "https": False})
        assert proxyTypeFromJson(raw) == PROXY_TYPE_SOCKS4

    def test_json_legacy(self):
        assert proxyTypeFromJson('{"proxy": "1.2.3.4:443", "https": true}') == PROXY_TYPE_HTTPS
        assert proxyTypeFromJson('{"proxy": "1.2.3.4:80", "https": false}') == PROXY_TYPE_HTTP
        assert proxyTypeFromJson('{"proxy": "1.2.3.4:80"}') == PROXY_TYPE_HTTP

    @pytest.mark.parametrize("raw", ["not-json", "", None, "[]"])
    def test_json_invalid_returns_none(self, raw):
        assert proxyTypeFromJson(raw) is None


class TestResolveFilterType:

    def test_no_filter(self):
        assert resolveFilterType() is None
        assert resolveFilterType(False) is None
        assert resolveFilterType(False, None) is None

    def test_legacy_https_bool(self):
        assert resolveFilterType(True) == PROXY_TYPE_HTTPS
        assert resolveFilterType(True, None) == PROXY_TYPE_HTTPS

    @pytest.mark.parametrize("value,expected", [
        ("http", PROXY_TYPE_HTTP),
        ("https", PROXY_TYPE_HTTPS),
        ("socks4", PROXY_TYPE_SOCKS4),
        ("sk5", PROXY_TYPE_SOCKS5),
    ])
    def test_proxy_type_arg(self, value, expected):
        assert resolveFilterType(False, value) == expected
        assert resolveFilterType(True, value) == expected

    def test_invalid_proxy_type_marked_invalid(self):
        assert resolveFilterType(False, "ftp") == INVALID_PROXY_TYPE
        assert resolveFilterType(True, "ftp") == INVALID_PROXY_TYPE

    def test_string_first_arg_legacy(self):
        assert resolveFilterType("socks5") == PROXY_TYPE_SOCKS5
        assert resolveFilterType("ftp") == INVALID_PROXY_TYPE
