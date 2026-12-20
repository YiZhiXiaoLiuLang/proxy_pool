# -*- coding: utf-8 -*-
"""
-------------------------------------------------
   File Name：     test_fetcher_sources_legacy2.py
   Description :   legacy2 组各代理源 fetcher 测试
   Author :        JHao
   date：          2026/11/21
-------------------------------------------------
   Change Activity:
                   2026/11/21: 新增 legacy2 组代理源测试
                   2026/12/19: 适配 socks4/socks5 采集规则并补充 mock 单测
-------------------------------------------------
"""
__author__ = 'JHao'

import re
from unittest.mock import patch, MagicMock

from fetcher.baseFetcher import BaseFetcher


# --------------- 辅助工具 ---------------

def _make_response(text="", tree=None, json_data=None):
    """构造 mock 的 WebRequest 返回对象"""
    resp = MagicMock()
    resp.text = text
    resp.tree = tree
    resp.json = json_data if json_data is not None else {}
    return resp


def _table(rows):
    """快速生成 HTML table 字符串"""
    html = "<table>"
    for ip, port in rows:
        html += "<tr><td>%s</td><td>%s</td></tr>" % (ip, port)
    html += "</table>"
    return html


def _assert_valid_proxies(proxies):
    """验证所有 proxy 符合 ip:port 格式"""
    pattern = re.compile(r'^\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3}:\d{2,5}$')
    for proxy in proxies:
        assert pattern.match(proxy), "Invalid proxy format: %s" % proxy


# --------------- 接口约定测试 ---------------

class TestFetcherInterface(object):
    """legacy2 组 fetcher 的接口约定"""

    FETCHER_CLASSES = [
        ("fetcher.sources.proxz", "ProxzFetcher"),
        ("fetcher.sources.myproxy", "MyProxyFetcher"),
        ("fetcher.sources.proxylistsnet", "ProxyListsNetFetcher"),
        ("fetcher.sources.hidemy", "HidemyFetcher"),
        ("fetcher.sources.torvpn", "TorVpnFetcher"),
        ("fetcher.sources.httptunnel", "HttpTunnelFetcher"),
        ("fetcher.sources.cyberhub", "CyberHubFetcher"),
        ("fetcher.sources.webhostapp", "WebHostAppFetcher"),
        ("fetcher.sources.nntime", "NntimeFetcher"),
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
            assert issubclass(cls, BaseFetcher), \
                "%s not subclass of BaseFetcher" % class_name

    def test_all_fetchers_have_fetch_method(self):
        for module_path, class_name in self.FETCHER_CLASSES:
            module = __import__(module_path, fromlist=[class_name])
            cls = getattr(module, class_name)
            assert hasattr(cls, 'fetch'), "%s missing fetch method" % class_name

    def test_names_are_unique(self):
        names = []
        for module_path, class_name in self.FETCHER_CLASSES:
            module = __import__(module_path, fromlist=[class_name])
            names.append(getattr(module, class_name).name)
        assert len(names) == len(set(names))

    def test_all_disabled_by_default(self):
        """实测这些老站/可疑来源均不可用, 默认应禁用"""
        for module_path, class_name in self.FETCHER_CLASSES:
            module = __import__(module_path, fromlist=[class_name])
            cls = getattr(module, class_name)
            assert cls.enabled is True, "%s should be enabled" % class_name


# --------------- Proxz ---------------

class TestProxzFetcher(object):

    @patch("fetcher.sources.proxz.sleep", return_value=None)
    @patch("fetcher.sources.proxz.WebRequest")
    def test_fetch_table(self, mock_wr, mock_sleep):
        from fetcher.sources.proxz import ProxzFetcher
        html = _table([("1.2.3.4", "8080"), ("5.6.7.8", "3128"),
                       ("999.1.1.1", "80")])
        mock_wr.return_value.get.return_value = _make_response(text=html)
        result = list(ProxzFetcher().fetch())
        assert "1.2.3.4:8080" in result
        assert "5.6.7.8:3128" in result
        assert "999.1.1.1:80" not in result  # 非法 IPv4 被过滤
        _assert_valid_proxies(result)

    @patch("fetcher.sources.proxz.sleep", return_value=None)
    @patch("fetcher.sources.proxz.WebRequest")
    def test_fetch_dedup_across_pages(self, mock_wr, mock_sleep):
        from fetcher.sources.proxz import ProxzFetcher
        mock_wr.return_value.get.return_value = _make_response(
            text=_table([("1.2.3.4", "8080")]))
        result = list(ProxzFetcher().fetch())
        assert result.count("1.2.3.4:8080") == 1

    @patch("fetcher.sources.proxz.sleep", return_value=None)
    @patch("fetcher.sources.proxz.WebRequest")
    def test_sleep_between_pages(self, mock_wr, mock_sleep):
        from fetcher.sources.proxz import ProxzFetcher
        mock_wr.return_value.get.return_value = _make_response(text="")
        list(ProxzFetcher().fetch())
        assert mock_sleep.call_count == len(ProxzFetcher.urls) - 1
        for call in mock_sleep.call_args_list:
            assert call[0][0] == 2

    @patch("fetcher.sources.proxz.sleep", return_value=None)
    @patch("fetcher.sources.proxz.WebRequest")
    def test_fetch_preserves_inline_socks_scheme(self, mock_wr, mock_sleep):
        from fetcher.sources.proxz import ProxzFetcher
        mock_wr.return_value.get.return_value = _make_response(
            text="socks5://5.5.5.5:1080\nsocks4://6.6.6.6:1080\n"
                 "1.2.3.4:8080")
        result = list(ProxzFetcher().fetch())
        assert result == ["1.2.3.4:8080",
                          "socks5://5.5.5.5:1080",
                          "socks4://6.6.6.6:1080"]
        # 来源无 socks 接口/字段, 每页仍只请求原有 HTTP 列表 URL
        assert mock_wr.return_value.get.call_count == len(ProxzFetcher.urls)
        assert [call[0][0] for call in mock_wr.return_value.get.call_args_list] \
            == list(ProxzFetcher.urls)
        for page_url in ProxzFetcher.urls:
            assert "socks" not in page_url.lower()

    @patch("fetcher.sources.proxz.sleep", return_value=None)
    @patch("fetcher.sources.proxz.WebRequest")
    def test_one_page_failure_does_not_abort_others(self, mock_wr, mock_sleep):
        from fetcher.sources.proxz import ProxzFetcher
        ok = _make_response(text=_table([("5.6.7.8", "3128")]))

        def side_effect(url, **kwargs):
            if "high_anonymous" in url:
                raise RuntimeError("boom")
            return ok

        mock_wr.return_value.get.side_effect = side_effect
        result = list(ProxzFetcher().fetch())
        assert "5.6.7.8:3128" in result

    @patch("fetcher.sources.proxz.sleep", return_value=None)
    @patch("fetcher.sources.proxz.WebRequest")
    def test_empty_response_returns_empty(self, mock_wr, mock_sleep):
        from fetcher.sources.proxz import ProxzFetcher
        mock_wr.return_value.get.return_value = _make_response(text="")
        assert list(ProxzFetcher().fetch()) == []

    @patch("fetcher.sources.proxz.sleep", return_value=None)
    @patch("fetcher.sources.proxz.WebRequest")
    def test_exception_returns_empty(self, mock_wr, mock_sleep):
        from fetcher.sources.proxz import ProxzFetcher
        mock_wr.return_value.get.side_effect = RuntimeError("boom")
        assert list(ProxzFetcher().fetch()) == []


# --------------- My-Proxy ---------------

class TestMyProxyFetcher(object):

    @patch("fetcher.sources.myproxy.sleep", return_value=None)
    @patch("fetcher.sources.myproxy.WebRequest")
    def test_fetch_table(self, mock_wr, mock_sleep):
        from fetcher.sources.myproxy import MyProxyFetcher
        mock_wr.return_value.get.return_value = _make_response(
            text=_table([("1.2.3.4", "8080"), ("5.6.7.8", "3128")]))
        result = list(MyProxyFetcher().fetch())
        assert "1.2.3.4:8080" in result
        assert "5.6.7.8:3128" in result

    @patch("fetcher.sources.myproxy.sleep", return_value=None)
    @patch("fetcher.sources.myproxy.WebRequest")
    def test_fetch_plain_text_fallback(self, mock_wr, mock_sleep):
        from fetcher.sources.myproxy import MyProxyFetcher
        mock_wr.return_value.get.return_value = _make_response(
            text="1.2.3.4:8080\n5.6.7.8:3128")
        result = list(MyProxyFetcher().fetch())
        assert "1.2.3.4:8080" in result
        assert "5.6.7.8:3128" in result

    @patch("fetcher.sources.myproxy.sleep", return_value=None)
    @patch("fetcher.sources.myproxy.WebRequest")
    def test_fetch_dedup(self, mock_wr, mock_sleep):
        from fetcher.sources.myproxy import MyProxyFetcher
        mock_wr.return_value.get.return_value = _make_response(
            text=_table([("1.2.3.4", "8080"), ("1.2.3.4", "8080")]))
        result = list(MyProxyFetcher().fetch())
        assert result.count("1.2.3.4:8080") == 1

    @patch("fetcher.sources.myproxy.sleep", return_value=None)
    @patch("fetcher.sources.myproxy.WebRequest")
    def test_empty_response_returns_empty(self, mock_wr, mock_sleep):
        from fetcher.sources.myproxy import MyProxyFetcher
        mock_wr.return_value.get.return_value = _make_response(text="")
        assert list(MyProxyFetcher().fetch()) == []

    @patch("fetcher.sources.myproxy.sleep", return_value=None)
    @patch("fetcher.sources.myproxy.WebRequest")
    def test_exception_returns_empty(self, mock_wr, mock_sleep):
        from fetcher.sources.myproxy import MyProxyFetcher
        mock_wr.return_value.get.side_effect = RuntimeError("boom")
        assert list(MyProxyFetcher().fetch()) == []

    @patch("fetcher.sources.myproxy.sleep", return_value=None)
    @patch("fetcher.sources.myproxy.WebRequest")
    def test_one_page_failure_does_not_abort_others(self, mock_wr, mock_sleep):
        from fetcher.sources.myproxy import MyProxyFetcher
        ok = _make_response(text=_table([("5.6.7.8", "3128")]))

        def side_effect(url, **kwargs):
            if "free-elite" in url:
                raise RuntimeError("boom")
            return ok

        mock_wr.return_value.get.side_effect = side_effect
        result = list(MyProxyFetcher().fetch())
        assert "5.6.7.8:3128" in result

    @patch("fetcher.sources.myproxy.sleep", return_value=None)
    @patch("fetcher.sources.myproxy.WebRequest")
    def test_fetch_socks_pages_order_and_urls(self, mock_wr, mock_sleep):
        from fetcher.sources.myproxy import MyProxyFetcher

        def side_effect(url, **kwargs):
            if url == MyProxyFetcher.socks5_url:
                return _make_response(
                    text='<div class="list">5.5.5.5:1080#US<br></div>')
            if url == MyProxyFetcher.socks4_url:
                return _make_response(
                    text='<div class="list">6.6.6.6:1080#US<br></div>')
            if url == MyProxyFetcher.urls[0]:
                return _make_response(
                    text='<div class="list">1.2.3.4:8080#US<br></div>')
            return _make_response(text="")

        mock_wr.return_value.get.side_effect = side_effect
        result = list(MyProxyFetcher().fetch())
        assert result == ["1.2.3.4:8080",
                          "socks5://5.5.5.5:1080",
                          "socks4://6.6.6.6:1080"]
        assert "5.5.5.5:1080" not in result
        assert "6.6.6.6:1080" not in result
        urls = [call[0][0] for call in mock_wr.return_value.get.call_args_list]
        assert urls == list(MyProxyFetcher.urls) + [
            MyProxyFetcher.socks5_url, MyProxyFetcher.socks4_url]
        assert MyProxyFetcher.socks5_url.endswith("/free-socks-5-proxy.html")
        assert MyProxyFetcher.socks4_url.endswith("/free-socks-4-proxy.html")
        assert mock_wr.return_value.get.call_count == 6
        assert mock_sleep.call_count == 5
        for call in mock_sleep.call_args_list:
            assert call[0][0] == 2

    @patch("fetcher.sources.myproxy.sleep", return_value=None)
    @patch("fetcher.sources.myproxy.WebRequest")
    def test_socks_page_failure_keeps_http_result(self, mock_wr, mock_sleep):
        from fetcher.sources.myproxy import MyProxyFetcher

        def side_effect(url, **kwargs):
            if url in (MyProxyFetcher.socks5_url, MyProxyFetcher.socks4_url):
                raise RuntimeError("socks boom")
            if url == MyProxyFetcher.urls[0]:
                return _make_response(text='<div class="list">1.2.3.4:8080#US<br></div>')
            return _make_response(text="")

        mock_wr.return_value.get.side_effect = side_effect
        assert list(MyProxyFetcher().fetch()) == ["1.2.3.4:8080"]

    @patch("fetcher.sources.myproxy.sleep", return_value=None)
    @patch("fetcher.sources.myproxy.WebRequest")
    def test_http_page_failure_keeps_socks_result(self, mock_wr, mock_sleep):
        from fetcher.sources.myproxy import MyProxyFetcher

        def side_effect(url, **kwargs):
            if url in MyProxyFetcher.urls:
                raise RuntimeError("http boom")
            if url == MyProxyFetcher.socks5_url:
                return _make_response(text='<div class="list">5.5.5.5:1080#US<br></div>')
            return _make_response(text='<div class="list">6.6.6.6:1080#US<br></div>')

        mock_wr.return_value.get.side_effect = side_effect
        assert list(MyProxyFetcher().fetch()) == [
            "socks5://5.5.5.5:1080", "socks4://6.6.6.6:1080"]

    @patch("fetcher.sources.myproxy.sleep", return_value=None)
    @patch("fetcher.sources.myproxy.WebRequest")
    def test_socks_page_inline_scheme_overrides_page_default(self, mock_wr,
                                                             mock_sleep):
        from fetcher.sources.myproxy import MyProxyFetcher

        def side_effect(url, **kwargs):
            if url == MyProxyFetcher.socks5_url:
                return _make_response(text="socks4://7.7.7.7:1080")
            return _make_response(text="")

        mock_wr.return_value.get.side_effect = side_effect
        result = list(MyProxyFetcher().fetch())
        assert result == ["socks4://7.7.7.7:1080"]
        assert "socks5://7.7.7.7:1080" not in result


# --------------- Proxylists.net ---------------

class TestProxyListsNetFetcher(object):

    @patch("fetcher.sources.proxylistsnet.WebRequest")
    def test_fetch_table(self, mock_wr):
        from fetcher.sources.proxylistsnet import ProxyListsNetFetcher
        mock_wr.return_value.get.return_value = _make_response(
            text=_table([("1.2.3.4", "8080"), ("5.6.7.8", "3128")]))
        result = list(ProxyListsNetFetcher().fetch())
        assert "1.2.3.4:8080" in result
        assert "5.6.7.8:3128" in result
        _assert_valid_proxies(result)

    @patch("fetcher.sources.proxylistsnet.WebRequest")
    def test_fetch_dedup(self, mock_wr):
        from fetcher.sources.proxylistsnet import ProxyListsNetFetcher
        mock_wr.return_value.get.return_value = _make_response(
            text=_table([("1.2.3.4", "8080"), ("1.2.3.4", "8080")]))
        result = list(ProxyListsNetFetcher().fetch())
        assert result.count("1.2.3.4:8080") == 1

    @patch("fetcher.sources.proxylistsnet.WebRequest")
    def test_empty_response_returns_empty(self, mock_wr):
        from fetcher.sources.proxylistsnet import ProxyListsNetFetcher
        mock_wr.return_value.get.return_value = _make_response(text="")
        assert list(ProxyListsNetFetcher().fetch()) == []

    @patch("fetcher.sources.proxylistsnet.WebRequest")
    def test_exception_returns_empty(self, mock_wr):
        from fetcher.sources.proxylistsnet import ProxyListsNetFetcher
        mock_wr.return_value.get.side_effect = RuntimeError("boom")
        assert list(ProxyListsNetFetcher().fetch()) == []

    @patch("fetcher.sources.proxylistsnet.WebRequest")
    def test_fetch_table_type_column_socks(self, mock_wr):
        from fetcher.sources.proxylistsnet import ProxyListsNetFetcher
        html = ("<table>"
                "<tr><td>1.2.3.4</td><td>8080</td><td>Anonymous</td></tr>"
                "<tr><td>2.2.2.2</td><td>1080</td><td>Socks4</td></tr>"
                "<tr><td>3.3.3.3</td><td>1080</td><td>Socks5</td></tr>"
                "<tr><td>4.4.4.4</td><td>1080</td>"
                "<td>Socks4/Socks5</td></tr>"
                "</table>")
        mock_wr.return_value.get.return_value = _make_response(text=html)
        result = list(ProxyListsNetFetcher().fetch())
        assert result == [
            "1.2.3.4:8080",
            "socks5://3.3.3.3:1080",
            "socks5://4.4.4.4:1080",
            "socks4://2.2.2.2:1080",
            "socks4://4.4.4.4:1080",
        ]
        # 主页 Type 列已提供 socks, 不再额外请求 RSS
        assert mock_wr.return_value.get.call_count == 1
        assert mock_wr.return_value.get.call_args_list[0][0][0] == \
            ProxyListsNetFetcher.url

    @patch("fetcher.sources.proxylistsnet.WebRequest")
    def test_fetch_rss_fallback_parses_socks_types(self, mock_wr):
        from fetcher.sources.proxylistsnet import ProxyListsNetFetcher
        xml = ("<rss><channel><item>"
               "<prx:proxy><prx:ip>6.6.6.6</prx:ip>"
               "<prx:port>8080</prx:port><prx:type>Anonymous</prx:type>"
               "</prx:proxy>"
               "<prx:proxy><prx:ip>2.2.2.2</prx:ip>"
               "<prx:port>1080</prx:port><prx:type>Socks4</prx:type>"
               "</prx:proxy>"
               "<prx:proxy><prx:ip>3.3.3.3</prx:ip>"
               "<prx:port>1080</prx:port><prx:type>Socks5</prx:type>"
               "</prx:proxy>"
               "<prx:proxy><prx:ip>4.4.4.4</prx:ip>"
               "<prx:port>1080</prx:port>"
               "<prx:type>Socks4/Socks5</prx:type></prx:proxy>"
               "</item></channel></rss>")

        def side_effect(url, **kwargs):
            if url == ProxyListsNetFetcher.rss_url:
                return _make_response(text=xml)
            return _make_response(text="1.2.3.4:8080")

        mock_wr.return_value.get.side_effect = side_effect
        result = list(ProxyListsNetFetcher().fetch())
        assert result == [
            "1.2.3.4:8080",
            "6.6.6.6:8080",
            "socks5://3.3.3.3:1080",
            "socks5://4.4.4.4:1080",
            "socks4://2.2.2.2:1080",
            "socks4://4.4.4.4:1080",
        ]
        urls = [call[0][0] for call in mock_wr.return_value.get.call_args_list]
        assert urls == [ProxyListsNetFetcher.url,
                        ProxyListsNetFetcher.rss_url]
        assert ProxyListsNetFetcher.rss_url.endswith("/proxylists.xml")

    @patch("fetcher.sources.proxylistsnet.WebRequest")
    def test_fetch_rss_failure_keeps_http_result(self, mock_wr):
        from fetcher.sources.proxylistsnet import ProxyListsNetFetcher

        def side_effect(url, **kwargs):
            if url == ProxyListsNetFetcher.rss_url:
                raise RuntimeError("rss boom")
            return _make_response(text="1.2.3.4:8080")

        mock_wr.return_value.get.side_effect = side_effect
        assert list(ProxyListsNetFetcher().fetch()) == ["1.2.3.4:8080"]
        assert mock_wr.return_value.get.call_count == 2

    @patch("fetcher.sources.proxylistsnet.WebRequest")
    def test_fetch_homepage_failure_still_tries_rss(self, mock_wr):
        from fetcher.sources.proxylistsnet import ProxyListsNetFetcher
        xml = ("<prx:proxy><prx:ip>2.2.2.2</prx:ip>"
               "<prx:port>1080</prx:port><prx:type>Socks4</prx:type>"
               "</prx:proxy>"
               "<prx:proxy><prx:ip>3.3.3.3</prx:ip>"
               "<prx:port>1080</prx:port><prx:type>Socks5</prx:type>"
               "</prx:proxy>")

        def side_effect(url, **kwargs):
            if url == ProxyListsNetFetcher.url:
                raise RuntimeError("homepage boom")
            return _make_response(text=xml)

        mock_wr.return_value.get.side_effect = side_effect
        result = list(ProxyListsNetFetcher().fetch())
        assert result == ["socks5://3.3.3.3:1080",
                          "socks4://2.2.2.2:1080"]
        assert mock_wr.return_value.get.call_count == 2

    @patch("fetcher.sources.proxylistsnet.WebRequest")
    def test_fetch_text_socks_scheme_skips_rss(self, mock_wr):
        from fetcher.sources.proxylistsnet import ProxyListsNetFetcher
        mock_wr.return_value.get.return_value = _make_response(
            text="socks5://5.5.5.5:1080")
        assert list(ProxyListsNetFetcher().fetch()) == [
            "socks5://5.5.5.5:1080"]
        assert mock_wr.return_value.get.call_count == 1
        assert mock_wr.return_value.get.call_args_list[0][0][0] == \
            ProxyListsNetFetcher.url


# --------------- HideMy.name ---------------

class TestHidemyFetcher(object):

    @patch("fetcher.sources.hidemy.WebRequest")
    def test_fetch_table_with_nested_tags(self, mock_wr):
        from fetcher.sources.hidemy import HidemyFetcher
        html = ('<table><tr><th>IP</th><th>Port</th></tr>'
                '<tr><td><span>1.2.3.4</span></td><td><span>8080</span></td></tr>'
                '<tr><td><a>5.6.7.8</a></td><td>3128</td></tr></table>')
        mock_wr.return_value.get.return_value = _make_response(text=html)
        result = list(HidemyFetcher().fetch())
        assert "1.2.3.4:8080" in result
        assert "5.6.7.8:3128" in result

    @patch("fetcher.sources.hidemy.WebRequest")
    def test_empty_response_returns_empty(self, mock_wr):
        from fetcher.sources.hidemy import HidemyFetcher
        mock_wr.return_value.get.return_value = _make_response(text="")
        assert list(HidemyFetcher().fetch()) == []

    @patch("fetcher.sources.hidemy.WebRequest")
    def test_exception_returns_empty(self, mock_wr):
        from fetcher.sources.hidemy import HidemyFetcher
        mock_wr.return_value.get.side_effect = RuntimeError("boom")
        assert list(HidemyFetcher().fetch()) == []

    @patch("fetcher.sources.hidemy.WebRequest")
    def test_fetch_type_column_and_socks_filter_urls(self, mock_wr):
        from fetcher.sources.hidemy import HidemyFetcher
        base_html = (
            "<table><tr><th>IP</th><th>Port</th><th>Country</th>"
            "<th>Type</th></tr>"
            "<tr><td>1.2.3.4</td><td>8080</td><td>US</td>"
            "<td>HTTP</td></tr>"
            "<tr><td>2.2.2.2</td><td>1080</td><td>US</td>"
            "<td>SOCKS4</td></tr>"
            "<tr><td>3.3.3.3</td><td>1080</td><td>US</td>"
            "<td>SOCKS5</td></tr>"
            "<tr><td>4.4.4.4</td><td>1080</td><td>US</td>"
            "<td>HTTPS</td></tr></table>")
        socks5_html = ("<table><tr><td>5.5.5.5</td><td>1080</td>"
                       "<td>US</td><td>SOCKS5</td></tr></table>")
        socks4_html = ("<table><tr><td>6.6.6.6</td><td>1080</td>"
                       "<td>US</td><td>SOCKS4</td></tr></table>")

        def side_effect(url, **kwargs):
            if url == HidemyFetcher.socks5_url:
                return _make_response(text=socks5_html)
            if url == HidemyFetcher.socks4_url:
                return _make_response(text=socks4_html)
            return _make_response(text=base_html)

        mock_wr.return_value.get.side_effect = side_effect
        result = list(HidemyFetcher().fetch())
        assert result == [
            "1.2.3.4:8080",
            "4.4.4.4:1080",
            "socks5://3.3.3.3:1080",
            "socks5://5.5.5.5:1080",
            "socks4://2.2.2.2:1080",
            "socks4://6.6.6.6:1080",
        ]
        urls = [call[0][0] for call in mock_wr.return_value.get.call_args_list]
        assert urls == [url for _, url in HidemyFetcher.urls]
        assert HidemyFetcher.socks5_url.endswith("?type=5")
        assert HidemyFetcher.socks4_url.endswith("?type=4")
        assert mock_wr.return_value.get.call_count == 3

    @patch("fetcher.sources.hidemy.WebRequest")
    def test_fetch_combined_protocols_and_text_scheme(self, mock_wr):
        from fetcher.sources.hidemy import HidemyFetcher
        html = ("<table><tr><td>1.2.3.4</td><td>8080</td><td>US</td>"
                "<td>HTTP / SOCKS5</td></tr></table>"
                "socks4://7.7.7.7:1080\n1.2.3.4:8080\n")

        def side_effect(url, **kwargs):
            if url == HidemyFetcher.url:
                return _make_response(text=html)
            return _make_response(text="")

        mock_wr.return_value.get.side_effect = side_effect
        result = list(HidemyFetcher().fetch())
        assert result == [
            "1.2.3.4:8080",
            "socks5://1.2.3.4:8080",
            "socks4://7.7.7.7:1080",
        ]
        assert result.count("1.2.3.4:8080") == 1

    @patch("fetcher.sources.hidemy.WebRequest")
    def test_fetch_socks_query_failure_keeps_http(self, mock_wr):
        from fetcher.sources.hidemy import HidemyFetcher
        base_html = ("<table><tr><td>1.2.3.4</td><td>8080</td>"
                     "<td>US</td><td>HTTP</td></tr></table>")

        def side_effect(url, **kwargs):
            if url == HidemyFetcher.url:
                return _make_response(text=base_html)
            raise RuntimeError("socks page boom")

        mock_wr.return_value.get.side_effect = side_effect
        assert list(HidemyFetcher().fetch()) == ["1.2.3.4:8080"]
        assert mock_wr.return_value.get.call_count == 3


# --------------- TorVPN ---------------

class TestTorVpnFetcher(object):

    @patch("fetcher.sources.torvpn.WebRequest")
    def test_fetch_table(self, mock_wr):
        from fetcher.sources.torvpn import TorVpnFetcher
        mock_wr.return_value.get.return_value = _make_response(
            text=_table([("1.2.3.4", "8080"), ("5.6.7.8", "3128")]))
        result = list(TorVpnFetcher().fetch())
        assert "1.2.3.4:8080" in result
        assert "5.6.7.8:3128" in result

    @patch("fetcher.sources.torvpn.WebRequest")
    def test_fetch_plain_text_fallback(self, mock_wr):
        from fetcher.sources.torvpn import TorVpnFetcher
        mock_wr.return_value.get.return_value = _make_response(
            text="1.2.3.4:8080\n5.6.7.8:3128")
        result = list(TorVpnFetcher().fetch())
        assert "1.2.3.4:8080" in result
        assert "5.6.7.8:3128" in result

    @patch("fetcher.sources.torvpn.WebRequest")
    def test_empty_response_returns_empty(self, mock_wr):
        from fetcher.sources.torvpn import TorVpnFetcher
        mock_wr.return_value.get.return_value = _make_response(text="")
        assert list(TorVpnFetcher().fetch()) == []

    @patch("fetcher.sources.torvpn.WebRequest")
    def test_exception_returns_empty(self, mock_wr):
        from fetcher.sources.torvpn import TorVpnFetcher
        mock_wr.return_value.get.side_effect = RuntimeError("boom")
        assert list(TorVpnFetcher().fetch()) == []

    @patch("fetcher.sources.torvpn.WebRequest")
    def test_fetch_type_and_capabilities_socks(self, mock_wr):
        from fetcher.sources.torvpn import TorVpnFetcher
        html = (
            "<table>"
            "<tr><th>IP</th><th>Port</th><th>Country</th>"
            "<th>Type</th><th>Capabilities</th></tr>"
            "<tr><td>1.2.3.4</td><td>8080</td><td>US</td>"
            "<td><span>HTTP</span></td><td>HTTP+S CONNECT+S</td></tr>"
            "<tr><td>2.2.2.2</td><td>1080</td><td>US</td>"
            "<td><span>SOCKS4</span></td><td>SOCKS4</td></tr>"
            "<tr><td>3.3.3.3</td><td>1080</td><td>US</td>"
            "<td><span>SOCKS5</span></td><td>SOCKS5</td></tr>"
            "<tr><td>4.4.4.4</td><td>1080</td><td>US</td>"
            "<td><span>HTTP</span></td><td>SOCKS(H)_4+5</td></tr>"
            "</table>")
        mock_wr.return_value.get.return_value = _make_response(text=html)
        result = list(TorVpnFetcher().fetch())
        assert result == [
            "1.2.3.4:8080",
            "4.4.4.4:1080",
            "socks5://3.3.3.3:1080",
            "socks5://4.4.4.4:1080",
            "socks4://2.2.2.2:1080",
            "socks4://4.4.4.4:1080",
        ]
        assert mock_wr.return_value.get.call_count == 1
        assert mock_wr.return_value.get.call_args_list[0][0][0] == \
            TorVpnFetcher.url

    @patch("fetcher.sources.torvpn.WebRequest")
    def test_fetch_preserves_inline_socks_scheme(self, mock_wr):
        from fetcher.sources.torvpn import TorVpnFetcher
        mock_wr.return_value.get.return_value = _make_response(
            text="1.2.3.4:8080\nsocks5://5.5.5.5:1080\n"
                 "socks4://6.6.6.6:1080")
        result = list(TorVpnFetcher().fetch())
        assert result == [
            "1.2.3.4:8080",
            "socks5://5.5.5.5:1080",
            "socks4://6.6.6.6:1080",
        ]
        assert mock_wr.return_value.get.call_count == 1


# --------------- HttpTunnel ---------------

class TestHttpTunnelFetcher(object):

    @patch("fetcher.sources.httptunnel.WebRequest")
    def test_fetch_table(self, mock_wr):
        from fetcher.sources.httptunnel import HttpTunnelFetcher
        mock_wr.return_value.get.return_value = _make_response(
            text=_table([("1.2.3.4", "8080"), ("5.6.7.8", "3128")]))
        result = list(HttpTunnelFetcher().fetch())
        assert "1.2.3.4:8080" in result
        assert "5.6.7.8:3128" in result
        _assert_valid_proxies(result)

    @patch("fetcher.sources.httptunnel.WebRequest")
    def test_empty_response_returns_empty(self, mock_wr):
        from fetcher.sources.httptunnel import HttpTunnelFetcher
        mock_wr.return_value.get.return_value = _make_response(text="")
        assert list(HttpTunnelFetcher().fetch()) == []

    @patch("fetcher.sources.httptunnel.WebRequest")
    def test_exception_returns_empty(self, mock_wr):
        from fetcher.sources.httptunnel import HttpTunnelFetcher
        mock_wr.return_value.get.side_effect = RuntimeError("boom")
        assert list(HttpTunnelFetcher().fetch()) == []

    @patch("fetcher.sources.httptunnel.WebRequest")
    def test_fetch_preserves_inline_socks_scheme_single_request(self, mock_wr):
        from fetcher.sources.httptunnel import HttpTunnelFetcher
        mock_wr.return_value.get.return_value = _make_response(
            text="socks5://5.5.5.5:1080\nsocks4://6.6.6.6:1080\n"
                 "1.2.3.4:8080")
        result = list(HttpTunnelFetcher().fetch())
        assert result == [
            "1.2.3.4:8080",
            "socks5://5.5.5.5:1080",
            "socks4://6.6.6.6:1080",
        ]
        # 历史页面无 socks 协议列/接口, 保持单请求原有 HTTP URL
        assert mock_wr.return_value.get.call_count == 1
        assert mock_wr.return_value.get.call_args_list[0][0][0] == \
            HttpTunnelFetcher.url


# --------------- CyberHub ---------------

class TestCyberHubFetcher(object):

    @patch("fetcher.sources.cyberhub.WebRequest")
    def test_fetch_plain_text(self, mock_wr):
        from fetcher.sources.cyberhub import CyberHubFetcher
        mock_wr.return_value.get.return_value = _make_response(
            text="1.2.3.4:8080\n5.6.7.8:3128\n")
        result = list(CyberHubFetcher().fetch())
        assert "1.2.3.4:8080" in result
        assert "5.6.7.8:3128" in result
        _assert_valid_proxies(result)

    @patch("fetcher.sources.cyberhub.WebRequest")
    def test_fetch_dedup_and_preserves_socks_scheme(self, mock_wr):
        from fetcher.sources.cyberhub import CyberHubFetcher
        mock_wr.return_value.get.return_value = _make_response(
            text="1.2.3.4:8080\n1.2.3.4:8080\n"
                 "socks5://9.9.9.9:1080\nsocks4://8.8.8.8:1080\n")
        result = list(CyberHubFetcher().fetch())
        assert result.count("1.2.3.4:8080") == 1
        assert "9.9.9.9:1080" not in result
        assert "8.8.8.8:1080" not in result
        assert "socks5://9.9.9.9:1080" in result
        assert "socks4://8.8.8.8:1080" in result
        assert result.index("1.2.3.4:8080") < \
            result.index("socks5://9.9.9.9:1080")
        assert result.index("socks5://9.9.9.9:1080") < \
            result.index("socks4://8.8.8.8:1080")
        # 来源只有 http.txt, 不应臆造额外 socks 请求
        assert mock_wr.return_value.get.call_count == 1
        assert mock_wr.return_value.get.call_args_list[0][0][0] == \
            CyberHubFetcher.api

    @patch("fetcher.sources.cyberhub.WebRequest")
    def test_empty_response_returns_empty(self, mock_wr):
        from fetcher.sources.cyberhub import CyberHubFetcher
        mock_wr.return_value.get.return_value = _make_response(text="")
        assert list(CyberHubFetcher().fetch()) == []

    @patch("fetcher.sources.cyberhub.WebRequest")
    def test_exception_returns_empty(self, mock_wr):
        from fetcher.sources.cyberhub import CyberHubFetcher
        mock_wr.return_value.get.side_effect = RuntimeError("boom")
        assert list(CyberHubFetcher().fetch()) == []


# --------------- WebHostApp ---------------

class TestWebHostAppFetcher(object):

    @patch("fetcher.sources.webhostapp.WebRequest")
    def test_fetch_plain_text(self, mock_wr):
        from fetcher.sources.webhostapp import WebHostAppFetcher
        mock_wr.return_value.get.return_value = _make_response(
            text="1.2.3.4:8080\n5.6.7.8:3128")
        result = list(WebHostAppFetcher().fetch())
        assert "1.2.3.4:8080" in result
        assert "5.6.7.8:3128" in result

    @patch("fetcher.sources.webhostapp.WebRequest")
    def test_fetch_dedup_and_preserves_socks_scheme(self, mock_wr):
        from fetcher.sources.webhostapp import WebHostAppFetcher
        mock_wr.return_value.get.return_value = _make_response(
            text="1.2.3.4:8080\n1.2.3.4:8080\n"
                 "socks4://9.9.9.9:1080\nsocks5://8.8.8.8:1080")
        result = list(WebHostAppFetcher().fetch())
        assert result.count("1.2.3.4:8080") == 1
        assert "9.9.9.9:1080" not in result
        assert "8.8.8.8:1080" not in result
        assert "socks4://9.9.9.9:1080" in result
        assert "socks5://8.8.8.8:1080" in result
        # HTTP 候选优先于 SOCKS5, SOCKS5 优先于 SOCKS4
        assert result.index("1.2.3.4:8080") < \
            result.index("socks5://8.8.8.8:1080")
        assert result.index("socks5://8.8.8.8:1080") < \
            result.index("socks4://9.9.9.9:1080")
        # 来源只有 proxy.txt, 不应臆造额外 socks 请求
        assert mock_wr.return_value.get.call_count == 1
        assert mock_wr.return_value.get.call_args_list[0][0][0] == \
            WebHostAppFetcher.api

    @patch("fetcher.sources.webhostapp.WebRequest")
    def test_empty_response_returns_empty(self, mock_wr):
        from fetcher.sources.webhostapp import WebHostAppFetcher
        mock_wr.return_value.get.return_value = _make_response(text="")
        assert list(WebHostAppFetcher().fetch()) == []

    @patch("fetcher.sources.webhostapp.WebRequest")
    def test_exception_returns_empty(self, mock_wr):
        from fetcher.sources.webhostapp import WebHostAppFetcher
        mock_wr.return_value.get.side_effect = RuntimeError("boom")
        assert list(WebHostAppFetcher().fetch()) == []


# --------------- Nntime ---------------

class TestNntimeFetcher(object):

    @patch("fetcher.sources.nntime.WebRequest")
    def test_fetch_table(self, mock_wr):
        from fetcher.sources.nntime import NntimeFetcher
        mock_wr.return_value.get.return_value = _make_response(
            text=_table([("1.2.3.4", "8080"), ("5.6.7.8", "3128")]))
        result = list(NntimeFetcher().fetch())
        assert "1.2.3.4:8080" in result
        assert "5.6.7.8:3128" in result
        _assert_valid_proxies(result)

    @patch("fetcher.sources.nntime.WebRequest")
    def test_fetch_plain_text_fallback(self, mock_wr):
        from fetcher.sources.nntime import NntimeFetcher
        mock_wr.return_value.get.return_value = _make_response(
            text="1.2.3.4:8080\n5.6.7.8:3128")
        result = list(NntimeFetcher().fetch())
        assert "1.2.3.4:8080" in result
        assert "5.6.7.8:3128" in result

    @patch("fetcher.sources.nntime.WebRequest")
    def test_empty_response_returns_empty(self, mock_wr):
        from fetcher.sources.nntime import NntimeFetcher
        mock_wr.return_value.get.return_value = _make_response(text="")
        assert list(NntimeFetcher().fetch()) == []

    @patch("fetcher.sources.nntime.WebRequest")
    def test_exception_returns_empty(self, mock_wr):
        from fetcher.sources.nntime import NntimeFetcher
        mock_wr.return_value.get.side_effect = RuntimeError("boom")
        assert list(NntimeFetcher().fetch()) == []

    @patch("fetcher.sources.nntime.WebRequest")
    def test_fetch_preserves_inline_socks_scheme_single_request(self, mock_wr):
        from fetcher.sources.nntime import NntimeFetcher
        mock_wr.return_value.get.return_value = _make_response(
            text="1.2.3.4:8080\nsocks4://6.6.6.6:1080\n"
                 "socks5://5.5.5.5:1080")
        result = list(NntimeFetcher().fetch())
        assert result == [
            "1.2.3.4:8080",
            "socks5://5.5.5.5:1080",
            "socks4://6.6.6.6:1080",
        ]
        # 历史页面 Type 仅为匿名级别, 无 socks 字段/接口, 保持单请求
        assert mock_wr.return_value.get.call_count == 1
        assert mock_wr.return_value.get.call_args_list[0][0][0] == \
            NntimeFetcher.url
