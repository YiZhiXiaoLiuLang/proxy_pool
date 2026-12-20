# -*- coding: utf-8 -*-
"""
-------------------------------------------------
   File Name：     test_fetcher_sources_poolaggr.py
   Description :   公共代理池聚合源测试
   Author :        JHao
   date：          2026/11/22
-------------------------------------------------
   Change Activity:
                   2026/11/22: 新增 poolaggr 聚合源测试
                   2026/12/19: 补充 socks4/socks5 协议字段与带 scheme 文本解析测试
-------------------------------------------------
"""
__author__ = 'JHao'

from unittest.mock import MagicMock, patch

import pytest

from fetcher.baseFetcher import BaseFetcher


CLASSES = [
    ("PoolAggrAli39105Fetcher", "poolaggr_ali_39_105", "http://39.105.98.233:5009", True),
    ("PoolAggrTencent182Fetcher", "poolaggr_tencent_182_254", "http://182.254.172.218:5010", True),
    ("PoolAggrTencentHk43Fetcher", "poolaggr_tencent_hk_43_154", "http://43.154.125.140:5010", True),
    ("PoolAggrAli47120Fetcher", "poolaggr_ali_47_120", "http://47.120.7.67:5010", True),
    ("PoolAggrLinode172Fetcher", "poolaggr_linode_172_104", "http://172.104.79.56:5050", True),
    ("PoolAggrAli12079Fetcher", "poolaggr_ali_120_79", "http://120.79.73.8:5010", True),
    ("PoolAggrAli47102Fetcher", "poolaggr_ali_47_102", "http://47.102.218.41:5010", True),
    ("PoolAggrHostPapa180Fetcher", "poolaggr_hostpapa_172_245_180", "http://172.245.180.249:5010", True),
    ("PoolAggrHostPapa240Fetcher", "poolaggr_hostpapa_172_245_240", "http://172.245.240.207:5010", False),
    ("PoolAggrAli47106Fetcher", "poolaggr_ali_47_106", "http://47.106.153.111:5010", True),
    ("PoolAggrPsychz108Fetcher", "poolaggr_psychz_108_181", "http://108.181.20.225:5010", True),
    ("PoolAggrTelecom120Fetcher", "poolaggr_telecom_120_132", "http://120.132.146.118:25010", True),
]


def _response(json_data=None, text=""):
    resp = MagicMock()
    resp.json = json_data if json_data is not None else {}
    resp.text = text
    return resp


def _cls(name):
    import fetcher.sources.poolaggr as module
    return getattr(module, name)


@pytest.mark.parametrize("class_name,name,url,enabled", CLASSES)
def test_interface(class_name, name, url, enabled):
    cls = _cls(class_name)
    assert issubclass(cls, BaseFetcher)
    assert cls.name == name
    assert cls.url == url
    assert cls.endpoint == url + "/all/"
    assert cls.enabled is enabled
    assert cls.interval == 6 * 60 * 60
    assert callable(cls.fetch)


def test_parse_list_filters_dead_and_dedups():
    cls = _cls("PoolAggrAli39105Fetcher")
    payload = [
        {"proxy": "1.2.3.4:8080", "last_status": True},
        {"proxy": "1.2.3.4:8080", "last_status": True},
        {"proxy": "5.6.7.8:3128", "last_status": False},
        {"proxy": "bad-value"},
        {"ip": "9.9.9.9", "port": 80, "last_status": True},
        "8.8.8.8:8000",
    ]
    with patch("fetcher.sources.poolaggr.WebRequest") as mock_wr:
        mock_wr.return_value.get.return_value = _response(json_data=payload)
        result = list(cls().fetch())
    assert result == ["1.2.3.4:8080", "9.9.9.9:80", "8.8.8.8:8000"]


def test_parse_dict_payload():
    cls = _cls("PoolAggrTencent182Fetcher")
    payload = {"proxies": [{"proxy": "1.2.3.4:8080"}, {"proxy": "5.6.7.8:3128"}]}
    with patch("fetcher.sources.poolaggr.WebRequest") as mock_wr:
        mock_wr.return_value.get.return_value = _response(json_data=payload)
        result = list(cls().fetch())
    assert result == ["1.2.3.4:8080", "5.6.7.8:3128"]


def test_text_fallback():
    cls = _cls("PoolAggrAli47106Fetcher")
    with patch("fetcher.sources.poolaggr.WebRequest") as mock_wr:
        mock_wr.return_value.get.return_value = _response(
            json_data={}, text="1.2.3.4:8080\n5.6.7.8:3128")
        result = list(cls().fetch())
    assert result == ["1.2.3.4:8080", "5.6.7.8:3128"]


def test_request_exception_does_not_raise():
    cls = _cls("PoolAggrPsychz108Fetcher")
    with patch("fetcher.sources.poolaggr.WebRequest") as mock_wr:
        mock_wr.return_value.get.side_effect = RuntimeError("boom")
        assert list(cls().fetch()) == []


def test_uses_own_endpoint():
    cls = _cls("PoolAggrTelecom120Fetcher")
    with patch("fetcher.sources.poolaggr.WebRequest") as mock_wr:
        mock_wr.return_value.get.return_value = _response(json_data=[])
        list(cls().fetch())
    assert mock_wr.return_value.get.call_args[0][0] == "http://120.132.146.118:25010/all/"
    assert mock_wr.return_value.get.call_args[1]["timeout"] == 10
    assert mock_wr.return_value.get.call_args[1]["retry_time"] == 1


@pytest.mark.parametrize("class_name,name,url,enabled", CLASSES)
def test_socks_fields_and_scheme_all_classes(class_name, name, url, enabled):
    """12 个聚合源均识别 protocol/type 字段与带 scheme 条目, 且只请求 /all/"""
    cls = _cls(class_name)
    payload = [
        {"proxy": "1.2.3.4:8080", "last_status": True},
        {"ip": "2.2.2.2", "port": 1080, "protocol": "socks5"},
        {"ip": "3.3.3.3", "port": 1080, "type": "sk4"},
        {"ip": "4.4.4.4", "port": 1080, "protocols": ["socks5h"]},
        {"proxy": "socks4a://5.5.5.5:1080"},
        {"proxy": "sk5://6.6.6.6:1080"},
        {"proxy": "http://7.7.7.7:3128"},
        {"ip": "8.8.8.8", "port": 3128, "protocol": "https"},
        "socks4://9.9.9.9:1080",
    ]
    with patch("fetcher.sources.poolaggr.WebRequest") as mock_wr:
        mock_wr.return_value.get.return_value = _response(json_data=payload)
        result = list(cls().fetch())
    assert result == [
        "1.2.3.4:8080",
        "7.7.7.7:3128",
        "8.8.8.8:3128",
        "socks5://2.2.2.2:1080",
        "socks5://4.4.4.4:1080",
        "socks5://6.6.6.6:1080",
        "socks4://3.3.3.3:1080",
        "socks4://5.5.5.5:1080",
        "socks4://9.9.9.9:1080",
    ]
    get = mock_wr.return_value.get
    # 12 个源均无独立 socks 接口, 只请求原有 /all/
    assert get.call_count == 1
    assert get.call_args[0][0] == url + "/all/"
    assert get.call_args[1]["timeout"] == 10
    assert get.call_args[1]["retry_time"] == 1


def test_combined_protocol_order_and_dedup():
    """组合协议按 HTTP -> SOCKS5 -> SOCKS4 输出并去重, 未知协议回退 HTTP"""
    cls = _cls("PoolAggrAli39105Fetcher")
    payload = [
        {"ip": "1.2.3.4", "port": 1080, "protocol": "HTTP, SOCKS4, SOCKS5"},
        {"proxy": "1.2.3.4:1080", "protocol": "http"},
        {"ip": "5.6.7.8", "port": 1080, "protocol": ["sk4", "sk5"]},
        {"ip": "9.9.9.9", "port": 8080, "protocol": "unknown"},
        {"ip": "10.0.0.1", "port": 1080, "protocol": "socks5"},
        {"proxy": "socks4://10.0.0.1:1080", "protocol": "socks4"},
    ]
    with patch("fetcher.sources.poolaggr.WebRequest") as mock_wr:
        mock_wr.return_value.get.return_value = _response(json_data=payload)
        result = list(cls().fetch())
    assert result == [
        "1.2.3.4:1080",
        "9.9.9.9:8080",
        "socks5://1.2.3.4:1080",
        "socks5://5.6.7.8:1080",
        "socks5://10.0.0.1:1080",
        "socks4://1.2.3.4:1080",
        "socks4://5.6.7.8:1080",
        "socks4://10.0.0.1:1080",
    ]
    assert len(result) == len(set(result))


def test_text_fallback_preserves_socks_scheme():
    """文本兜底: 带 scheme 的行规范化为 socks4:// / socks5://, http scheme 去前缀"""
    cls = _cls("PoolAggrAli47106Fetcher")
    text = ("1.2.3.4:8080\n"
            "socks5://5.6.7.8:1080\n"
            "sk4://9.9.9.9:1080\n"
            "socks4a://10.0.0.1:1080\n"
            "socks5h://10.0.0.2:1080\n"
            "http://11.0.0.1:8080\n")
    with patch("fetcher.sources.poolaggr.WebRequest") as mock_wr:
        mock_wr.return_value.get.return_value = _response(
            json_data={}, text=text)
        result = list(cls().fetch())
    assert result == [
        "1.2.3.4:8080",
        "11.0.0.1:8080",
        "socks5://5.6.7.8:1080",
        "socks5://10.0.0.2:1080",
        "socks4://9.9.9.9:1080",
        "socks4://10.0.0.1:1080",
    ]


def test_all_dead_returns_empty():
    cls = _cls("PoolAggrAli12079Fetcher")
    payload = [
        {"proxy": "1.2.3.4:8080", "last_status": False},
        {"ip": "5.6.7.8", "port": 1080, "protocol": "socks5",
         "last_status": False},
    ]
    with patch("fetcher.sources.poolaggr.WebRequest") as mock_wr:
        mock_wr.return_value.get.return_value = _response(json_data=payload)
        assert list(cls().fetch()) == []


def test_empty_list_returns_empty():
    cls = _cls("PoolAggrHostPapa240Fetcher")
    with patch("fetcher.sources.poolaggr.WebRequest") as mock_wr:
        mock_wr.return_value.get.return_value = _response(json_data=[])
        assert list(cls().fetch()) == []
    assert mock_wr.return_value.get.call_count == 1
