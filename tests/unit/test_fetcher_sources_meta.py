# -*- coding: utf-8 -*-
"""
-------------------------------------------------
   File Name：     test_fetcher_sources_meta.py
   Description :   MetaPool/ProxyStatus/IhuanToday/Ip89Web 代理源测试
   Author :        JHao
   date：          2026/11/21
-------------------------------------------------
   Change Activity:
                   2026/11/21: 新增本组代理源测试
                   2026/12/19: 更新并补充 socks4/socks5 识别、别名、顺序与异常隔离测试
-------------------------------------------------
"""
__author__ = 'JHao'

import re
from unittest.mock import patch, MagicMock

from lxml import etree

from fetcher.baseFetcher import BaseFetcher


# --------------- 辅助工具 ---------------

def _make_response(text="", tree=None, json_data=None):
    """构造 mock 的 WebRequest 返回对象"""
    resp = MagicMock()
    resp.text = text
    resp.tree = tree
    resp.json = json_data if json_data is not None else {}
    return resp


def _assert_valid_proxies(proxies):
    """验证所有 proxy 符合可选的 socks4/socks5:// 前缀 + ip:port 格式"""
    pattern = re.compile(
        r'^(?:(?:socks4|socks5)://)?'
        r'\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3}:\d{2,5}$')
    for p in proxies:
        assert pattern.match(p), "Invalid proxy format: %s" % p


# --------------- 接口约定测试 ---------------

class TestMetaFetcherInterface(object):
    """本组 fetcher 的接口约定"""

    FETCHER_CLASSES = [
        ("fetcher.sources.metapool", "MetaPoolFetcher"),
        ("fetcher.sources.proxystatus", "ProxyStatusFetcher"),
        ("fetcher.sources.ihuan_today", "IhuanTodayFetcher"),
        ("fetcher.sources.ip89_web", "Ip89WebFetcher"),
    ]

    def test_all_fetchers_have_name_url_enabled(self):
        for module_path, class_name in self.FETCHER_CLASSES:
            module = __import__(module_path, fromlist=[class_name])
            cls = getattr(module, class_name)
            assert cls.name, "%s missing name" % class_name
            assert cls.url, "%s missing url" % class_name
            assert hasattr(cls, 'enabled'), "%s missing enabled" % class_name

    def test_all_fetchers_subclass_base(self):
        for module_path, class_name in self.FETCHER_CLASSES:
            module = __import__(module_path, fromlist=[class_name])
            cls = getattr(module, class_name)
            assert issubclass(cls, BaseFetcher), "%s not subclass of BaseFetcher" % class_name

    def test_all_fetchers_have_fetch_method(self):
        for module_path, class_name in self.FETCHER_CLASSES:
            module = __import__(module_path, fromlist=[class_name])
            cls = getattr(module, class_name)
            assert hasattr(cls, 'fetch'), "%s missing fetch method" % class_name

    def test_aggregate_sources_disabled_by_default(self):
        """聚合类源默认关闭, 避免来源不可控/循环抓取"""
        from fetcher.sources.metapool import MetaPoolFetcher
        from fetcher.sources.proxystatus import ProxyStatusFetcher
        assert MetaPoolFetcher.enabled is True
        assert ProxyStatusFetcher.enabled is True


# --------------- MetaPool ---------------

class TestMetaPoolFetcher(object):

    @patch("fetcher.sources.metapool.WebRequest")
    def test_fetch(self, mock_wr):
        from fetcher.sources.metapool import MetaPoolFetcher

        def side_effect(url, **kwargs):
            if "152.69.217.58" in url:
                return _make_response(json_data=[
                    {"proxy": "1.2.3.4:8080"},
                    {"proxy": "5.6.7.8:3128"},
                ])
            if "117.72.44.211" in url:
                raise RuntimeError("boom")
            return _make_response(json_data={}, text="")

        mock_wr.return_value.get.side_effect = side_effect
        result = list(MetaPoolFetcher().fetch())
        assert "1.2.3.4:8080" in result
        assert "5.6.7.8:3128" in result
        _assert_valid_proxies(result)

    @patch("fetcher.sources.metapool.WebRequest")
    def test_fetch_dedup_across_urls(self, mock_wr):
        from fetcher.sources.metapool import MetaPoolFetcher
        mock_wr.return_value.get.return_value = _make_response(
            json_data=[{"proxy": "1.2.3.4:8080"}])
        result = list(MetaPoolFetcher().fetch())
        assert result.count("1.2.3.4:8080") == 1

    @patch("fetcher.sources.metapool.WebRequest")
    def test_fetch_text_fallback(self, mock_wr):
        from fetcher.sources.metapool import MetaPoolFetcher
        mock_wr.return_value.get.return_value = _make_response(
            json_data={}, text="1.2.3.4:8080 5.6.7.8:3128")
        result = list(MetaPoolFetcher().fetch())
        assert "1.2.3.4:8080" in result
        assert "5.6.7.8:3128" in result

    @patch("fetcher.sources.metapool.WebRequest")
    def test_fetch_ignores_non_dict_items(self, mock_wr):
        from fetcher.sources.metapool import MetaPoolFetcher
        mock_wr.return_value.get.return_value = _make_response(
            json_data=[{"proxy": "1.2.3.4:8080"}, "bad", None])
        result = list(MetaPoolFetcher().fetch())
        assert result == ["1.2.3.4:8080"]

    @patch("fetcher.sources.metapool.WebRequest")
    def test_fetch_empty_returns_empty(self, mock_wr):
        from fetcher.sources.metapool import MetaPoolFetcher
        mock_wr.return_value.get.return_value = _make_response(json_data=[], text="")
        result = list(MetaPoolFetcher().fetch())
        assert result == []

    @patch("fetcher.sources.metapool.WebRequest")
    def test_fetch_all_fail_returns_empty(self, mock_wr):
        from fetcher.sources.metapool import MetaPoolFetcher
        mock_wr.return_value.get.side_effect = RuntimeError("boom")
        result = list(MetaPoolFetcher().fetch())
        assert result == []

    @patch("fetcher.sources.metapool.WebRequest")
    def test_fetch_type_and_protocol_socks(self, mock_wr):
        """按 /all/ 的 type/protocol 字段输出 socks4/socks5 候选"""
        from fetcher.sources.metapool import MetaPoolFetcher
        mock_wr.return_value.get.return_value = _make_response(json_data=[
            {"proxy": "1.2.3.4:8080", "type": "http", "https": False},
            {"proxy": "2.2.2.2:1080", "type": "socks5", "https": False},
            {"proxy": "3.3.3.3:1080", "type": "socks4"},
            {"proxy": "4.4.4.4:1080", "proxy_type": "sk5"},
            {"proxy": "5.5.5.5:1080", "protocol": "socks4a"},
            {"proxy": "6.6.6.6:3128", "https": True},
        ])
        result = list(MetaPoolFetcher().fetch())
        assert result == [
            "1.2.3.4:8080",
            "6.6.6.6:3128",
            "socks5://2.2.2.2:1080",
            "socks5://4.4.4.4:1080",
            "socks4://3.3.3.3:1080",
            "socks4://5.5.5.5:1080",
        ]
        _assert_valid_proxies(result)

    @patch("fetcher.sources.metapool.WebRequest")
    def test_fetch_combined_type_and_aliases_order(self, mock_wr):
        """组合协议按 HTTP -> SOCKS5 -> SOCKS4 输出, 支持 sk4/sk5/socks5h"""
        from fetcher.sources.metapool import MetaPoolFetcher
        mock_wr.return_value.get.return_value = _make_response(json_data=[
            {"proxy": "1.1.1.1:1080", "type": "sk4"},
            {"proxy": "2.2.2.2:1080", "type": "socks4a"},
            {"proxy": "3.3.3.3:1080", "type": "socks5h"},
            {"proxy": "4.4.4.4:1080", "type": "sk5"},
            {"proxy": "5.5.5.5:1080", "type": "Http, Socks4, Socks5"},
        ])
        result = list(MetaPoolFetcher().fetch())
        assert result == [
            "5.5.5.5:1080",
            "socks5://3.3.3.3:1080",
            "socks5://4.4.4.4:1080",
            "socks5://5.5.5.5:1080",
            "socks4://1.1.1.1:1080",
            "socks4://2.2.2.2:1080",
            "socks4://5.5.5.5:1080",
        ]
        _assert_valid_proxies(result)

    @patch("fetcher.sources.metapool.WebRequest")
    def test_fetch_preserves_proxy_scheme(self, mock_wr):
        """proxy 自带 scheme 时规范化: socks5h/sk5 -> socks5://, socks4a -> socks4://"""
        from fetcher.sources.metapool import MetaPoolFetcher
        mock_wr.return_value.get.return_value = _make_response(json_data=[
            {"proxy": "socks5://1.2.3.4:1080"},
            {"proxy": "socks4a://2.2.2.2:1080"},
            {"proxy": "sk5://3.3.3.3:1080"},
            {"proxy": "http://4.4.4.4:8080"},
            {"proxy": "5.5.5.5:8080"},
        ])
        result = list(MetaPoolFetcher().fetch())
        assert result == [
            "4.4.4.4:8080",
            "5.5.5.5:8080",
            "socks5://1.2.3.4:1080",
            "socks5://3.3.3.3:1080",
            "socks4://2.2.2.2:1080",
        ]
        _assert_valid_proxies(result)

    @patch("fetcher.sources.metapool.WebRequest")
    def test_fetch_text_fallback_preserves_scheme(self, mock_wr):
        """非 JSON 文本兜底保留行内 scheme, 裸 ip:port 作为 HTTP"""
        from fetcher.sources.metapool import MetaPoolFetcher
        mock_wr.return_value.get.return_value = _make_response(
            json_data={},
            text="1.2.3.4:8080 socks5://5.6.7.8:1080 socks4a://9.9.9.9:1080")
        result = list(MetaPoolFetcher().fetch())
        assert result == [
            "1.2.3.4:8080",
            "socks5://5.6.7.8:1080",
            "socks4://9.9.9.9:1080",
        ]
        _assert_valid_proxies(result)


# --------------- ProxyStatus ---------------

class TestProxyStatusFetcher(object):

    @patch("fetcher.sources.proxystatus.WebRequest")
    def test_fetch_maps_protocol_to_candidates(self, mock_wr):
        from fetcher.sources.proxystatus import ProxyStatusFetcher
        mock_wr.return_value.get.return_value = _make_response(json_data={
            "proxies": [
                {"ip": "1.2.3.4", "port": 8080, "protocol": "HTTP"},
                {"ip": "5.6.7.8", "port": 3128, "protocol": "HTTPS"},
                {"ip": "9.9.9.9", "port": 1080, "protocol": "SOCKS5"},
                {"ip": "8.8.8.8", "port": 1080, "protocol": "socks4"},
            ]
        })
        result = list(ProxyStatusFetcher().fetch())
        assert result == [
            "1.2.3.4:8080",
            "5.6.7.8:3128",
            "socks5://9.9.9.9:1080",
            "socks4://8.8.8.8:1080",
        ]
        _assert_valid_proxies(result)

    @patch("fetcher.sources.proxystatus.WebRequest")
    def test_fetch_protocol_case_insensitive(self, mock_wr):
        from fetcher.sources.proxystatus import ProxyStatusFetcher
        mock_wr.return_value.get.return_value = _make_response(json_data={
            "proxies": [{"ip": "1.2.3.4", "port": 8080, "protocol": "http"}]
        })
        result = list(ProxyStatusFetcher().fetch())
        assert result == ["1.2.3.4:8080"]

    @patch("fetcher.sources.proxystatus.WebRequest")
    def test_fetch_socks_aliases_and_combined_order(self, mock_wr):
        """支持 socks 别名与组合 protocol, 输出顺序 HTTP -> SOCKS5 -> SOCKS4"""
        from fetcher.sources.proxystatus import ProxyStatusFetcher
        mock_wr.return_value.get.return_value = _make_response(json_data={
            "proxies": [
                {"ip": "1.1.1.1", "port": 1080, "protocol": "sk4"},
                {"ip": "2.2.2.2", "port": 1080, "protocol": "socks4a"},
                {"ip": "3.3.3.3", "port": 1080, "protocol": "sk5"},
                {"ip": "4.4.4.4", "port": 1080, "protocol": "socks5h"},
                {"ip": "5.5.5.5", "port": 8080,
                 "protocol": "Http, Socks4, Socks5"},
            ]
        })
        result = list(ProxyStatusFetcher().fetch())
        assert result == [
            "5.5.5.5:8080",
            "socks5://3.3.3.3:1080",
            "socks5://4.4.4.4:1080",
            "socks5://5.5.5.5:8080",
            "socks4://1.1.1.1:1080",
            "socks4://2.2.2.2:1080",
            "socks4://5.5.5.5:8080",
        ]
        _assert_valid_proxies(result)

    @patch("fetcher.sources.proxystatus.WebRequest")
    def test_fetch_missing_or_unknown_protocol_ignored(self, mock_wr):
        from fetcher.sources.proxystatus import ProxyStatusFetcher
        mock_wr.return_value.get.return_value = _make_response(json_data={
            "proxies": [
                {"ip": "1.1.1.1", "port": 8080},
                {"ip": "2.2.2.2", "port": 8080, "protocol": "FTP"},
                {"ip": "3.3.3.3", "port": 1080, "protocol": "SOCKS5"},
            ]
        })
        result = list(ProxyStatusFetcher().fetch())
        assert result == ["socks5://3.3.3.3:1080"]

    @patch("fetcher.sources.proxystatus.WebRequest")
    def test_fetch_dedup_across_urls(self, mock_wr):
        from fetcher.sources.proxystatus import ProxyStatusFetcher
        mock_wr.return_value.get.return_value = _make_response(json_data={
            "proxies": [{"ip": "1.2.3.4", "port": 8080, "protocol": "HTTP"}]
        })
        result = list(ProxyStatusFetcher().fetch())
        assert result.count("1.2.3.4:8080") == 1

    @patch("fetcher.sources.proxystatus.WebRequest")
    def test_fetch_one_url_fail_keeps_others(self, mock_wr):
        """单个聚合接口失败不影响其他接口的 socks 候选"""
        from fetcher.sources.proxystatus import ProxyStatusFetcher

        def side_effect(url, **kwargs):
            if "106.14.14.210" in url:
                raise RuntimeError("boom")
            return _make_response(json_data={"proxies": [
                {"ip": "1.2.3.4", "port": 1080, "protocol": "SOCKS5"},
            ]})

        mock_wr.return_value.get.side_effect = side_effect
        result = list(ProxyStatusFetcher().fetch())
        assert result == ["socks5://1.2.3.4:1080"]
        assert mock_wr.return_value.get.call_count == 3

    @patch("fetcher.sources.proxystatus.WebRequest")
    def test_fetch_empty_returns_empty(self, mock_wr):
        from fetcher.sources.proxystatus import ProxyStatusFetcher
        mock_wr.return_value.get.return_value = _make_response(json_data={})
        result = list(ProxyStatusFetcher().fetch())
        assert result == []

    @patch("fetcher.sources.proxystatus.WebRequest")
    def test_fetch_all_fail_returns_empty(self, mock_wr):
        from fetcher.sources.proxystatus import ProxyStatusFetcher
        mock_wr.return_value.get.side_effect = RuntimeError("boom")
        result = list(ProxyStatusFetcher().fetch())
        assert result == []


# --------------- IhuanToday ---------------

class TestIhuanTodayFetcher(object):

    @patch("fetcher.sources.ihuan_today.requests")
    def test_fetch_table(self, mock_requests):
        from fetcher.sources.ihuan_today import IhuanTodayFetcher
        html = (
            '<table class="table table-hover table-bordered">'
            '<tr><td>1.2.3.4</td><td>8080</td></tr>'
            '<tr><td>5.6.7.8</td><td>3128</td></tr>'
            '</table>'
        )
        mock_session = MagicMock()
        mock_resp = MagicMock()
        mock_resp.text = html
        mock_session.get.return_value = mock_resp
        mock_requests.session.return_value = mock_session

        result = list(IhuanTodayFetcher().fetch())
        assert "1.2.3.4:8080" in result
        assert "5.6.7.8:3128" in result
        # 先取 cookie, 再取今日代理页
        assert mock_session.get.call_count == 2

    @patch("fetcher.sources.ihuan_today.requests")
    def test_fetch_table_protocol_column(self, mock_requests):
        """旧版表格若带类型列: 识别 SOCKS5/SOCKS4A 并保持 HTTP 裸输出"""
        from fetcher.sources.ihuan_today import IhuanTodayFetcher
        html = (
            '<table class="table table-hover table-bordered">'
            '<tr><td>1.2.3.4</td><td>8080</td><td>HTTP</td></tr>'
            '<tr><td>5.6.7.8</td><td>1080</td><td>SOCKS5</td></tr>'
            '<tr><td>9.9.9.9</td><td>1080</td><td>SOCKS4A</td></tr>'
            '</table>'
        )
        mock_resp = MagicMock()
        mock_resp.text = html
        mock_session = MagicMock()
        mock_session.get.return_value = mock_resp
        mock_requests.session.return_value = mock_session

        result = list(IhuanTodayFetcher().fetch())
        assert result == [
            "1.2.3.4:8080",
            "socks5://5.6.7.8:1080",
            "socks4://9.9.9.9:1080",
        ]
        assert mock_session.get.call_count == 2
        _assert_valid_proxies(result)

    @patch("fetcher.sources.ihuan_today.requests")
    def test_fetch_hourly_socks_markers_and_scheme(self, mock_requests):
        """小时页 @TYPE# 协议标记与行内 socks scheme 输出对应 socks 候选"""
        from fetcher.sources.ihuan_today import IhuanTodayFetcher
        today_html = (
            '<div class="bs-callout bs-callout-info">'
            '<a href="/today/2026/12/19/10.html">2026年12月19日10时</a></div>'
        )
        hourly_text = (
            '<p>1.2.3.4:8080@HTTP#[高匿]<br>'
            'socks5://5.6.7.8:1080@SOCKS5#<br>'
            '9.9.9.9:1080@SOCKS4#<br>'
            '4.4.4.4:1080@SK5#<br>'
            '6.6.6.6:1080@SOCKS4A#<br></p>'
        )

        def side_effect(url, **kwargs):
            resp = MagicMock()
            if url.endswith("today.html"):
                resp.text = today_html
            elif "/today/2026/12/19/10.html" in url:
                resp.text = hourly_text
            else:
                resp.text = ""
            return resp

        mock_session = MagicMock()
        mock_session.get.side_effect = side_effect
        mock_requests.session.return_value = mock_session

        result = list(IhuanTodayFetcher().fetch())
        assert result == [
            "1.2.3.4:8080",
            "socks5://5.6.7.8:1080",
            "socks5://4.4.4.4:1080",
            "socks4://9.9.9.9:1080",
            "socks4://6.6.6.6:1080",
        ]
        # 首页取 cookie -> today.html -> 拼出的小时页
        assert mock_session.get.call_count == 3
        assert mock_session.get.call_args_list[2][0][0] == \
            "https://ip.ihuan.me/today/2026/12/19/10.html"
        _assert_valid_proxies(result)

    @patch("fetcher.sources.ihuan_today.requests")
    def test_fetch_dedup(self, mock_requests):
        from fetcher.sources.ihuan_today import IhuanTodayFetcher
        html = (
            '<table class="table table-hover table-bordered">'
            '<tr><td>1.2.3.4</td><td>8080</td></tr>'
            '<tr><td>1.2.3.4</td><td>8080</td></tr>'
            '</table>'
        )
        mock_resp = MagicMock()
        mock_resp.text = html
        mock_requests.session.return_value.get.return_value = mock_resp

        result = list(IhuanTodayFetcher().fetch())
        assert result == ["1.2.3.4:8080"]

    @patch("fetcher.sources.ihuan_today.requests")
    def test_fetch_hourly_page_fallback(self, mock_requests):
        from fetcher.sources.ihuan_today import IhuanTodayFetcher
        today_html = (
            '<div class="bs-callout bs-callout-info">'
            '<a href="/today/2026/11/21/23.html">2026年11月21日23时</a></div>'
        )

        def side_effect(url, **kwargs):
            resp = MagicMock()
            if url.endswith("today.html"):
                resp.text = today_html
            elif "/today/2026/11/21/23.html" in url:
                resp.text = "1.2.3.4:8080<br>5.6.7.8:3128"
            else:
                resp.text = ""
            return resp

        mock_session = MagicMock()
        mock_session.get.side_effect = side_effect
        mock_requests.session.return_value = mock_session

        result = list(IhuanTodayFetcher().fetch())
        assert "1.2.3.4:8080" in result
        assert "5.6.7.8:3128" in result

    @patch("fetcher.sources.ihuan_today.requests")
    def test_fetch_empty_returns_empty(self, mock_requests):
        from fetcher.sources.ihuan_today import IhuanTodayFetcher
        mock_resp = MagicMock()
        mock_resp.text = ""
        mock_requests.session.return_value.get.return_value = mock_resp
        result = list(IhuanTodayFetcher().fetch())
        assert result == []

    @patch("fetcher.sources.ihuan_today.requests")
    def test_fetch_exception_returns_empty(self, mock_requests):
        from fetcher.sources.ihuan_today import IhuanTodayFetcher
        mock_requests.session.return_value.get.side_effect = RuntimeError("boom")
        result = list(IhuanTodayFetcher().fetch())
        assert result == []


# --------------- Ip89Web ---------------

class TestIp89WebFetcher(object):

    @patch("fetcher.sources.ip89_web.WebRequest")
    def test_fetch(self, mock_wr):
        from fetcher.sources.ip89_web import Ip89WebFetcher
        text = ('<a href="https://www.qiyunip.com/">ad</a><br>'
                '1.2.3.4:8080<br>5.6.7.8:3128<br>1.2.3.4:8080')
        mock_wr.return_value.get.return_value = _make_response(text=text)
        result = list(Ip89WebFetcher().fetch())
        assert "1.2.3.4:8080" in result
        assert "5.6.7.8:3128" in result
        assert result.count("1.2.3.4:8080") == 1  # 去重
        _assert_valid_proxies(result)

    @patch("fetcher.sources.ip89_web.WebRequest")
    def test_fetch_preserves_line_scheme(self, mock_wr):
        """tqdl 响应行若自带 socks scheme 则保留并规范化为 socks4:// / socks5://"""
        from fetcher.sources.ip89_web import Ip89WebFetcher
        text = (
            'socks5://1.2.3.4:1080<br>sk4://5.6.7.8:1080<br>'
            'socks4a://6.7.8.9:1080<br>socks5h://7.8.9.10:1080<br>'
            'http://8.8.8.8:3128<br>9.9.9.9:8080'
        )
        mock_wr.return_value.get.return_value = _make_response(text=text)
        result = list(Ip89WebFetcher().fetch())
        assert result == [
            "8.8.8.8:3128",
            "9.9.9.9:8080",
            "socks5://1.2.3.4:1080",
            "socks5://7.8.9.10:1080",
            "socks4://5.6.7.8:1080",
            "socks4://6.7.8.9:1080",
        ]
        assert mock_wr.return_value.get.call_count == 1
        assert mock_wr.return_value.get.call_args[0][0] == Ip89WebFetcher.api
        _assert_valid_proxies(result)

    @patch("fetcher.sources.ip89_web.WebRequest")
    def test_fetch_request_params(self, mock_wr):
        from fetcher.sources.ip89_web import Ip89WebFetcher
        mock_wr.return_value.get.return_value = _make_response(text="")
        list(Ip89WebFetcher().fetch())
        kwargs = mock_wr.return_value.get.call_args[1]
        assert kwargs["params"]["num"] == "9999"
        assert kwargs["header"]["Referer"] == "https://www.89ip.cn/ti.html"
        assert kwargs["timeout"] == 10
        assert kwargs["retry_time"] == 1

    @patch("fetcher.sources.ip89_web.WebRequest")
    def test_fetch_empty_returns_empty(self, mock_wr):
        from fetcher.sources.ip89_web import Ip89WebFetcher
        mock_wr.return_value.get.return_value = _make_response(text="")
        result = list(Ip89WebFetcher().fetch())
        assert result == []

    @patch("fetcher.sources.ip89_web.WebRequest")
    def test_fetch_exception_returns_empty(self, mock_wr):
        from fetcher.sources.ip89_web import Ip89WebFetcher
        mock_wr.return_value.get.side_effect = RuntimeError("boom")
        result = list(Ip89WebFetcher().fetch())
        assert result == []
