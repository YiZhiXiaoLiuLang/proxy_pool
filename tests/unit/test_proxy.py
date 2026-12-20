# -*- coding: utf-8 -*-
"""
-------------------------------------------------
   File Name：     testProxy.py
   Description :   Proxy类单元测试
   Author :        JHao
   date：          2026/5/28
-------------------------------------------------
   Change Activity:
                   2026/05/28:
                   2026/12/19: 新增代理类型(type/https/socks4/socks5)序列化与 scheme 解析测试
                   2026/12/19: 新增 isp 属性序列化测试
-------------------------------------------------
"""
__author__ = 'JHao'

import json
import pytest
from helper.proxy import Proxy


class TestProxyInit:
    """Proxy 构造测试"""

    def test_default_values(self):
        p = Proxy("1.2.3.4:8080")
        assert p.proxy == "1.2.3.4:8080"
        assert p.fail_count == 0
        assert p.region == ""
        assert p.isp == ""
        assert p.anonymous == ""
        assert p.source == ""
        assert p.check_count == 0
        assert p.last_status == ""
        assert p.last_time == ""
        assert p.https is False

    def test_custom_values(self):
        p = Proxy(
            "5.6.7.8:443",
            fail_count=3,
            region="US",
            isp="United States|California|Mountain View|Google LLC",
            anonymous="high",
            source="freeProxy01",
            check_count=10,
            last_status=True,
            last_time="2024-01-01 00:00:00",
            https=True,
        )
        assert p.proxy == "5.6.7.8:443"
        assert p.fail_count == 3
        assert p.region == "US"
        assert p.isp == "United States|California|Mountain View|Google LLC"
        assert p.anonymous == "high"
        assert p.source == "freeProxy01"
        assert p.check_count == 10
        assert p.last_status is True
        assert p.last_time == "2024-01-01 00:00:00"
        assert p.https is True

    def test_source_with_slash(self):
        """source 含 / 时应被拆分为列表，读回时用 / 连接"""
        p = Proxy("1.2.3.4:8080", source="freeProxy01/freeProxy02")
        assert p.source == "freeProxy01/freeProxy02"


class TestProxySerialization:
    """序列化 / 反序列化测试"""

    def test_to_dict_keys(self):
        p = Proxy("1.2.3.4:8080")
        d = p.to_dict
        expected_keys = {"proxy", "type", "https", "fail_count", "region", "isp",
                         "anonymous", "source", "check_count", "last_status", "last_time"}
        assert set(d.keys()) == expected_keys

    def test_to_dict_values(self):
        p = Proxy("1.2.3.4:8080", source="test", https=True)
        d = p.to_dict
        assert d["proxy"] == "1.2.3.4:8080"
        assert d["https"] is True
        assert d["source"] == "test"
        assert d["fail_count"] == 0

    def test_to_json_is_valid_json(self):
        p = Proxy("1.2.3.4:8080", source="test")
        j = p.to_json
        d = json.loads(j)
        assert d["proxy"] == "1.2.3.4:8080"

    def test_create_from_json_roundtrip(self):
        """to_json -> createFromJson 往返一致性"""
        original = Proxy("10.0.0.1:3128", source="freeProxy01/freeProxy02",
                         https=True, fail_count=2, region="CN",
                         isp="中国|江苏省|南京市|南京新锋信息")
        restored = Proxy.createFromJson(original.to_json)
        assert restored.proxy == original.proxy
        assert restored.https == original.https
        assert restored.fail_count == original.fail_count
        assert restored.region == original.region
        assert restored.isp == original.isp
        assert restored.source == original.source

    def test_create_from_json_minimal(self):
        """createFromJson 缺少字段时使用默认值"""
        j = '{"proxy": "1.2.3.4:8080"}'
        p = Proxy.createFromJson(j)
        assert p.proxy == "1.2.3.4:8080"
        assert p.fail_count == 0
        assert p.region == ""
        assert p.isp == ""
        assert p.https is False

    def test_create_from_json_with_slash_source(self):
        """source 含 / 的 JSON 反序列化"""
        j = '{"proxy": "1.2.3.4:8080", "source": "freeProxy01/freeProxy02", "https": false}'
        p = Proxy.createFromJson(j)
        assert p.source == "freeProxy01/freeProxy02"

    def test_to_dict_to_json_consistency(self):
        """to_dict 和 to_json 数据一致"""
        p = Proxy("1.2.3.4:8080", source="test", https=True, fail_count=1)
        d = p.to_dict
        j = json.loads(p.to_json)
        assert d == j


class TestProxySetters:
    """setter 测试"""

    def test_fail_count_setter(self):
        p = Proxy("1.2.3.4:8080")
        p.fail_count = 5
        assert p.fail_count == 5

    def test_check_count_setter(self):
        p = Proxy("1.2.3.4:8080")
        p.check_count = 10
        assert p.check_count == 10

    def test_last_status_setter(self):
        p = Proxy("1.2.3.4:8080")
        p.last_status = True
        assert p.last_status is True

    def test_last_time_setter(self):
        p = Proxy("1.2.3.4:8080")
        p.last_time = "2024-01-01 12:00:00"
        assert p.last_time == "2024-01-01 12:00:00"

    def test_https_setter(self):
        p = Proxy("1.2.3.4:8080")
        p.https = True
        assert p.https is True

    def test_region_setter(self):
        p = Proxy("1.2.3.4:8080")
        p.region = "US"
        assert p.region == "US"

    def test_isp_setter(self):
        p = Proxy("1.2.3.4:8080")
        p.isp = "中国|江苏省|南京市|南京新锋信息"
        assert p.isp == "中国|江苏省|南京市|南京新锋信息"


class TestProxyAddSource:
    """add_source 测试"""

    def test_add_source(self):
        p = Proxy("1.2.3.4:8080", source="src1")
        p.add_source("src2")
        assert "src1" in p.source
        assert "src2" in p.source

    def test_add_source_dedup(self):
        """重复 source 不应重复添加"""
        p = Proxy("1.2.3.4:8080", source="src1")
        p.add_source("src1")
        assert p.source.count("src1") == 1

    def test_add_source_empty_string(self):
        """空字符串不应添加"""
        p = Proxy("1.2.3.4:8080", source="src1")
        p.add_source("")
        assert p.source == "src1"

    def test_add_source_none(self):
        """None 不应添加"""
        p = Proxy("1.2.3.4:8080", source="src1")
        p.add_source(None)
        assert p.source == "src1"


class TestProxyType:
    """代理类型 type 与旧 https 属性兼容测试"""

    def test_default_type_is_http(self):
        p = Proxy("1.2.3.4:8080")
        assert p.type == "http"
        assert p.proxy_type == "http"
        assert p.https is False

    def test_https_true_sets_type_https(self):
        p = Proxy("5.6.7.8:443", https=True)
        assert p.type == "https"
        assert p.https is True

    @pytest.mark.parametrize("input_type,expected", [
        ("socks4", "socks4"),
        ("sk4", "socks4"),
        ("SOCKS5", "socks5"),
        ("sk5", "socks5"),
        ("socks5h", "socks5"),
    ])
    def test_explicit_socks_type(self, input_type, expected):
        p = Proxy("1.2.3.4:1080", type=input_type)
        assert p.type == expected
        assert p.https is False

    def test_proxy_type_keyword_alias(self):
        p = Proxy("1.2.3.4:1080", proxy_type="socks5")
        assert p.type == "socks5"

    @pytest.mark.parametrize("candidate,expected_type,expected_proxy", [
        ("socks4://1.2.3.4:1080", "socks4", "1.2.3.4:1080"),
        ("socks5://1.2.3.4:1080", "socks5", "1.2.3.4:1080"),
        ("sk4://1.2.3.4:1080", "socks4", "1.2.3.4:1080"),
        ("sk5://1.2.3.4:1080", "socks5", "1.2.3.4:1080"),
        ("http://1.2.3.4:8080", "http", "1.2.3.4:8080"),
        ("https://1.2.3.4:443", "https", "1.2.3.4:443"),
    ])
    def test_scheme_candidate_parsed(self, candidate, expected_type, expected_proxy):
        p = Proxy(candidate)
        assert p.type == expected_type
        assert p.proxy == expected_proxy

    def test_explicit_type_overrides_scheme(self):
        p = Proxy("socks5://1.2.3.4:1080", type="socks4")
        assert p.type == "socks4"
        assert p.proxy == "1.2.3.4:1080"

    def test_invalid_type_raises(self):
        with pytest.raises(ValueError):
            Proxy("1.2.3.4:8080", type="ftp")

    def test_type_setter_normalizes_alias(self):
        p = Proxy("1.2.3.4:8080")
        p.type = "sk5"
        p.proxy_type = "sk4"
        assert p.type == "socks4"

    def test_type_setter_invalid_raises(self):
        p = Proxy("1.2.3.4:8080")
        with pytest.raises(ValueError):
            p.type = "ftp"

    def test_https_setter_only_affects_http_types(self):
        p = Proxy("1.2.3.4:8080")
        p.https = True
        assert p.type == "https"
        p.https = False
        assert p.type == "http"

        s = Proxy("1.2.3.4:1080", type="socks5")
        s.https = True
        assert s.type == "socks5"
        assert s.https is False

    def test_to_dict_and_json_include_type(self):
        p = Proxy("1.2.3.4:1080", type="socks5", source="test")
        assert p.to_dict["type"] == "socks5"
        assert p.to_dict["https"] is False
        assert json.loads(p.to_json)["type"] == "socks5"

    def test_roundtrip_socks_type(self):
        original = Proxy("1.2.3.4:1080", type="socks4", source="test", fail_count=2)
        restored = Proxy.createFromJson(original.to_json)
        assert restored.proxy == "1.2.3.4:1080"
        assert restored.type == "socks4"
        assert restored.https is False
        assert restored.fail_count == 2

    def test_create_from_json_legacy_without_type(self):
        """旧数据无 type 字段时按 https 布尔推断类型"""
        https_proxy = Proxy.createFromJson('{"proxy": "1.2.3.4:443", "https": true}')
        http_proxy = Proxy.createFromJson('{"proxy": "1.2.3.4:80", "https": false}')
        assert https_proxy.type == "https"
        assert https_proxy.https is True
        assert http_proxy.type == "http"
        assert http_proxy.https is False

    def test_to_json_includes_isp(self):
        p = Proxy("1.2.3.4:8080", source="test",
                  isp="中国|江苏省|南京市|南京新锋信息")
        assert p.to_dict["isp"] == "中国|江苏省|南京市|南京新锋信息"
        assert json.loads(p.to_json)["isp"] == "中国|江苏省|南京市|南京新锋信息"