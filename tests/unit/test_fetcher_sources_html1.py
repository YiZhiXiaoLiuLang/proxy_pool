# -*- coding: utf-8 -*-
"""
-------------------------------------------------
   File Name：     test_fetcher_sources_html1.py
   Description :   html1 组各代理源 fetcher 测试
   Author :        JHao
   date：          2026/11/21
-------------------------------------------------
   Change Activity:
                   2026/11/21: 新增 html1 组代理源测试
                   2026/12/19: 适配 socks 页面/协议列采集, 补充 socks4/socks5 规则测试
-------------------------------------------------
"""
__author__ = 'JHao'

import base64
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
    """验证所有 proxy 符合 ip:port 或 socks4:// / socks5://ip:port 格式"""
    pattern = re.compile(
        r'^(?:(?:socks4|socks5)://)?\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3}:\d{2,5}$')
    for p in proxies:
        assert pattern.match(p), f"Invalid proxy format: {p}"


# --------------- 接口约定测试 ---------------

class TestFetcherInterface(object):
    """html1 组 fetcher 的接口约定"""

    FETCHER_CLASSES = [
        ("fetcher.sources.proxylistplus", "ProxyListPlusFetcher"),
        ("fetcher.sources.freeproxylistnet", "FreeProxyListNetFetcher"),
        ("fetcher.sources.proxylistorg", "ProxyListOrgFetcher"),
        ("fetcher.sources.freeproxylistcc", "FreeProxyListCcFetcher"),
        ("fetcher.sources.proxytools", "ProxyToolsFetcher"),
        ("fetcher.sources.qiyunip", "QiyunipFetcher"),
        ("fetcher.sources.qydaili", "QydailiFetcher"),
        ("fetcher.sources.proxy5", "Proxy5Fetcher"),
    ]

    def test_all_fetchers_have_name_url_enabled(self):
        for module_path, class_name in self.FETCHER_CLASSES:
            module = __import__(module_path, fromlist=[class_name])
            cls = getattr(module, class_name)
            assert cls.name, f"{class_name} missing name"
            assert cls.url, f"{class_name} missing url"
            assert hasattr(cls, 'enabled'), f"{class_name} missing enabled"

    def test_all_fetchers_subclass_base(self):
        for module_path, class_name in self.FETCHER_CLASSES:
            module = __import__(module_path, fromlist=[class_name])
            cls = getattr(module, class_name)
            assert issubclass(cls, BaseFetcher), f"{class_name} not subclass of BaseFetcher"

    def test_all_fetchers_have_fetch_method(self):
        for module_path, class_name in self.FETCHER_CLASSES:
            module = __import__(module_path, fromlist=[class_name])
            cls = getattr(module, class_name)
            assert hasattr(cls, 'fetch'), f"{class_name} missing fetch method"

    def test_enabled_flags_match_probe_result(self):
        """enabled 反映实测结论: 可解析为 True, 不可达/无数据为 False"""
        expected = {
            "proxylistplus": True,      # 每页 50 条
            "freeproxylistnet": True,
            "proxylistorg": True,
            "freeproxylistcc": True,
            "proxytools": True,
            "qiyunip": True,            # 15 条可解析
            "qydaili": True,
            "proxy5": True,
        }
        for module_path, class_name in self.FETCHER_CLASSES:
            module = __import__(module_path, fromlist=[class_name])
            cls = getattr(module, class_name)
            assert cls.enabled == expected[cls.name], \
                f"{cls.name} enabled should be {expected[cls.name]}"


# --------------- ProxyListPlus ---------------

class TestProxyListPlusFetcher(object):

    @patch("fetcher.sources.proxylistplus.sleep", return_value=None)
    @patch("fetcher.sources.proxylistplus.WebRequest")
    def test_fetch(self, mock_wr, mock_sleep):
        from fetcher.sources.proxylistplus import ProxyListPlusFetcher
        html = ('<tr><td>1.2.3.4</td><td>8080</td></tr>'
                '<tr><td>5.6.7.8</td><td>3128</td></tr>')
        mock_wr.return_value.get.return_value = _make_response(text=html)
        result = list(ProxyListPlusFetcher().fetch())
        _assert_valid_proxies(result)
        assert "1.2.3.4:8080" in result
        assert "5.6.7.8:3128" in result

    @patch("fetcher.sources.proxylistplus.sleep", return_value=None)
    @patch("fetcher.sources.proxylistplus.WebRequest")
    def test_fetch_dedup(self, mock_wr, mock_sleep):
        from fetcher.sources.proxylistplus import ProxyListPlusFetcher
        html = '<tr><td>1.2.3.4</td><td>8080</td></tr>'
        mock_wr.return_value.get.return_value = _make_response(text=html)
        result = list(ProxyListPlusFetcher().fetch())
        assert result.count("1.2.3.4:8080") == 1

    @patch("fetcher.sources.proxylistplus.sleep", return_value=None)
    @patch("fetcher.sources.proxylistplus.WebRequest")
    def test_empty_response_returns_empty(self, mock_wr, mock_sleep):
        from fetcher.sources.proxylistplus import ProxyListPlusFetcher
        mock_wr.return_value.get.return_value = _make_response(text="")
        assert list(ProxyListPlusFetcher().fetch()) == []

    @patch("fetcher.sources.proxylistplus.sleep", return_value=None)
    @patch("fetcher.sources.proxylistplus.WebRequest")
    def test_exception_does_not_raise(self, mock_wr, mock_sleep):
        from fetcher.sources.proxylistplus import ProxyListPlusFetcher
        mock_wr.return_value.get.side_effect = RuntimeError("boom")
        assert list(ProxyListPlusFetcher().fetch()) == []

    @staticmethod
    def _socks_tree(rows):
        html = ("<table><tr><th>Proxy</th><th>Port</th><th>Type</th>"
                "<th>Country</th></tr>")
        for cells in rows:
            html += "<tr>" + "".join("<td>%s</td>" % cell for cell in cells) + "</tr>"
        html += "</table>"
        return etree.HTML(html)

    @patch("fetcher.sources.proxylistplus.sleep", return_value=None)
    @patch("fetcher.sources.proxylistplus.WebRequest")
    def test_http_and_socks_pages_requests(self, mock_wr, mock_sleep):
        from fetcher.sources.proxylistplus import ProxyListPlusFetcher
        mock_wr.return_value.get.return_value = _make_response(text="")
        list(ProxyListPlusFetcher().fetch())
        urls = [call[0][0]
                for call in mock_wr.return_value.get.call_args_list]
        assert urls == [
            "https://list.proxylistplus.com/Fresh-HTTP-Proxy-List-1",
            "https://list.proxylistplus.com/Fresh-HTTP-Proxy-List-2",
            "https://list.proxylistplus.com/Socks-List-1",
            "https://list.proxylistplus.com/Socks-List-2",
        ]
        assert mock_wr.return_value.get.call_count == 4
        assert mock_sleep.call_count == 3

    @patch("fetcher.sources.proxylistplus.sleep", return_value=None)
    @patch("fetcher.sources.proxylistplus.WebRequest")
    def test_fetch_socks_pages_by_type(self, mock_wr, mock_sleep):
        from fetcher.sources.proxylistplus import ProxyListPlusFetcher
        http_resp = _make_response(
            text="<tr><td>9.9.9.9</td><td>8080</td></tr>")
        socks1 = self._socks_tree([
            # 真实行首存在空单元格
            ("", "1.2.3.4", "1080", "Socks5", "Germany"),
            ("", "1.2.3.4", "1080", "Socks5", "Germany"),
            ("", "5.6.7.8", "1081", "Socks4", "US"),
        ])
        socks2 = self._socks_tree([
            ("", "1.2.3.4", "1080", "Socks5", "Germany"),
            ("", "4.4.4.4", "1082", "SOCKS5", "JP"),
            ("", "6.6.6.6", "1083", "sk4", "JP"),
            ("", "7.7.7.7", "1084", "socks5h", "JP"),
        ])

        def side_effect(url, **kwargs):
            if url.endswith("Socks-List-1"):
                return _make_response(tree=socks1)
            if url.endswith("Socks-List-2"):
                return _make_response(tree=socks2)
            return http_resp

        mock_wr.return_value.get.side_effect = side_effect
        result = list(ProxyListPlusFetcher().fetch())
        _assert_valid_proxies(result)
        assert result.count("9.9.9.9:8080") == 1
        assert result.count("socks5://1.2.3.4:1080") == 1
        assert "socks4://5.6.7.8:1081" in result
        assert "socks5://4.4.4.4:1082" in result
        assert "socks4://6.6.6.6:1083" in result
        assert "socks5://7.7.7.7:1084" in result

    @patch("fetcher.sources.proxylistplus.sleep", return_value=None)
    @patch("fetcher.sources.proxylistplus.WebRequest")
    def test_socks_text_response_without_tree(self, mock_wr, mock_sleep):
        from fetcher.sources.proxylistplus import ProxyListPlusFetcher
        http_resp = _make_response(text="")
        socks_html = (
            "<table><tr><th>Proxy</th><th>Port</th><th>Type</th></tr>"
            "<tr><td></td><td>1.2.3.4</td><td>1080</td>"
            "<td>Socks5</td></tr>"
            "<tr><td></td><td>5.6.7.8</td><td>1081</td>"
            "<td><strong>Socks4</strong></td></tr></table>")

        def side_effect(url, **kwargs):
            if "Socks-List" in url:
                return _make_response(text=socks_html)
            return http_resp

        mock_wr.return_value.get.side_effect = side_effect
        result = list(ProxyListPlusFetcher().fetch())
        assert result == [
            "socks5://1.2.3.4:1080",
            "socks4://5.6.7.8:1081",
        ]

    @patch("fetcher.sources.proxylistplus.sleep", return_value=None)
    @patch("fetcher.sources.proxylistplus.WebRequest")
    def test_socks_failure_keeps_http(self, mock_wr, mock_sleep):
        from fetcher.sources.proxylistplus import ProxyListPlusFetcher
        http_resp = _make_response(
            text="<tr><td>9.9.9.9</td><td>8080</td></tr>")

        def side_effect(url, **kwargs):
            if "Socks-List" in url:
                raise RuntimeError("socks down")
            return http_resp

        mock_wr.return_value.get.side_effect = side_effect
        result = list(ProxyListPlusFetcher().fetch())
        assert result == ["9.9.9.9:8080"]


# --------------- FreeProxyListNet ---------------

class TestFreeProxyListNetFetcher(object):

    @staticmethod
    def _table(rows, headers=("IP:Port", "Protocol")):
        html = "<table><tr>" + "".join(
            "<th>%s</th>" % h for h in headers) + "</tr>"
        for row in rows:
            html += "<tr>" + "".join(
                "<td>%s</td>" % cell for cell in row) + "</tr>"
        html += "</table>"
        return etree.HTML(html)

    @patch("fetcher.sources.freeproxylistnet.WebRequest")
    def test_fetch_from_textarea(self, mock_wr):
        from fetcher.sources.freeproxylistnet import FreeProxyListNetFetcher
        html = ('<div id="raw"><div><div><div>x</div>'
                '<div><textarea>1.2.3.4:8080\n5.6.7.8:3128</textarea></div>'
                '</div></div></div>')
        tree = etree.HTML(html)
        mock_wr.return_value.get.return_value = _make_response(tree=tree)
        result = list(FreeProxyListNetFetcher().fetch())
        assert "1.2.3.4:8080" in result
        assert "5.6.7.8:3128" in result

    @patch("fetcher.sources.freeproxylistnet.WebRequest")
    def test_fetch_text_fallback(self, mock_wr):
        from fetcher.sources.freeproxylistnet import FreeProxyListNetFetcher
        mock_wr.return_value.get.return_value = _make_response(
            tree=None, text="<p>1.2.3.4:8080 5.6.7.8:3128</p>")
        result = list(FreeProxyListNetFetcher().fetch())
        assert "1.2.3.4:8080" in result
        assert "5.6.7.8:3128" in result

    @patch("fetcher.sources.freeproxylistnet.WebRequest")
    def test_fetch_dedup(self, mock_wr):
        from fetcher.sources.freeproxylistnet import FreeProxyListNetFetcher
        html = ('<div id="raw"><div><div><div>x</div>'
                '<div><textarea>1.2.3.4:8080\n1.2.3.4:8080</textarea></div>'
                '</div></div></div>')
        tree = etree.HTML(html)
        mock_wr.return_value.get.return_value = _make_response(tree=tree)
        result = list(FreeProxyListNetFetcher().fetch())
        assert result.count("1.2.3.4:8080") == 1

    @patch("fetcher.sources.freeproxylistnet.WebRequest")
    def test_empty_response_returns_empty(self, mock_wr):
        from fetcher.sources.freeproxylistnet import FreeProxyListNetFetcher
        mock_wr.return_value.get.return_value = _make_response(tree=None, text="")
        assert list(FreeProxyListNetFetcher().fetch()) == []

    @patch("fetcher.sources.freeproxylistnet.WebRequest")
    def test_exception_does_not_raise(self, mock_wr):
        from fetcher.sources.freeproxylistnet import FreeProxyListNetFetcher
        mock_wr.return_value.get.side_effect = RuntimeError("boom")
        assert list(FreeProxyListNetFetcher().fetch()) == []

    @patch("fetcher.sources.freeproxylistnet.WebRequest")
    def test_fetch_protocol_column_and_socks_page(self, mock_wr):
        from fetcher.sources.freeproxylistnet import FreeProxyListNetFetcher
        main_tree = self._table([
            ("1.2.3.4<span class='fpl-port'>:8080</span>", "HTTP"),
            ("5.6.7.8<span class='fpl-port'>:1081</span>", "SOCKS4"),
            ("9.9.9.9:1082", "SOCKS5"),
            ("4.4.4.4:1083", "HTTPS"),
            ("6.6.6.6:1084", "HTTP, SOCKS4, SOCKS5"),
            ("10.0.0.1:1080", "HTTP"),
        ])
        socks_tree = self._table(
            [
                ("10.0.0.1<span class='fpl-port'>:1080</span>",
                 "US", "United States", "SOCKS5", "elite"),
                ("11.0.0.1:1081", "DE", "Germany", "SOCKS4", "elite"),
                ("12.0.0.1:1082", "FR", "France", "SK5", "anonymous"),
                ("13.0.0.1:1083", "FR", "France", "SK4", "anonymous"),
                ("14.0.0.1:1084", "FR", "France", "socks4a", "elite"),
                ("15.0.0.1:1085", "FR", "France", "socks5h", "elite"),
            ],
            headers=("IP:Port", "Code", "Country", "Socks Version", "Anonymity"))

        def side_effect(url, **kwargs):
            if url == "https://free-proxy-list.net/socks-proxy.html":
                return _make_response(tree=socks_tree)
            return _make_response(tree=main_tree)

        mock_wr.return_value.get.side_effect = side_effect
        result = list(FreeProxyListNetFetcher().fetch())
        _assert_valid_proxies(result)
        urls = [call[0][0]
                for call in mock_wr.return_value.get.call_args_list]
        assert urls == [
            "https://free-proxy-list.net/",
            "https://free-proxy-list.net/socks-proxy.html",
        ]
        assert "1.2.3.4:8080" in result
        assert "4.4.4.4:1083" in result
        assert "socks4://5.6.7.8:1081" in result
        assert "socks5://9.9.9.9:1082" in result
        assert "6.6.6.6:1084" in result
        assert "socks5://6.6.6.6:1084" in result
        assert "socks4://6.6.6.6:1084" in result
        assert "socks5://11.0.0.1:1081" not in result
        assert "socks4://11.0.0.1:1081" in result
        assert "socks5://12.0.0.1:1082" in result
        assert "socks4://13.0.0.1:1083" in result
        assert "socks4://14.0.0.1:1084" in result
        assert "socks5://15.0.0.1:1085" in result
        # 同一 ip:port 同时出现时按 HTTP -> SOCKS5 -> SOCKS4 顺序输出, 框架先到先得
        assert result.index("10.0.0.1:1080") < result.index("socks5://10.0.0.1:1080")
        assert result.index("6.6.6.6:1084") < result.index("socks5://6.6.6.6:1084")
        assert result.index("socks5://6.6.6.6:1084") < result.index("socks4://6.6.6.6:1084")
        assert mock_wr.return_value.get.call_count == 2

    @patch("fetcher.sources.freeproxylistnet.WebRequest")
    def test_fetch_text_table_protocol_and_socks_page(self, mock_wr):
        from fetcher.sources.freeproxylistnet import FreeProxyListNetFetcher
        main_html = (
            "<table><tr><th>IP:Port</th><th>Protocol</th></tr>"
            "<tr><td>1.2.3.4:8080</td><td>HTTP</td></tr>"
            "<tr><td>5.6.7.8:1081</td><td>SOCKS4</td></tr></table>")
        socks_html = (
            "<table><tr><th>IP:Port</th><th>Code</th><th>Country</th>"
            "<th>Socks Version</th></tr>"
            "<tr><td>9.9.9.9:1082</td><td>US</td><td>United States</td>"
            "<td>SOCKS5</td></tr></table>")

        def side_effect(url, **kwargs):
            if url.endswith("/socks-proxy.html"):
                return _make_response(text=socks_html)
            return _make_response(text=main_html)

        mock_wr.return_value.get.side_effect = side_effect
        result = list(FreeProxyListNetFetcher().fetch())
        assert result == [
            "1.2.3.4:8080",
            "socks5://9.9.9.9:1082",
            "socks4://5.6.7.8:1081",
        ]

    @patch("fetcher.sources.freeproxylistnet.WebRequest")
    def test_socks_page_failure_keeps_http(self, mock_wr):
        from fetcher.sources.freeproxylistnet import FreeProxyListNetFetcher
        main_tree = self._table([
            ("1.2.3.4:8080", "HTTP"),
            ("5.6.7.8:1081", "SOCKS4"),
        ])

        def side_effect(url, **kwargs):
            if url.endswith("/socks-proxy.html"):
                raise RuntimeError("socks page down")
            return _make_response(tree=main_tree)

        mock_wr.return_value.get.side_effect = side_effect
        result = list(FreeProxyListNetFetcher().fetch())
        assert result == ["1.2.3.4:8080", "socks4://5.6.7.8:1081"]

    @patch("fetcher.sources.freeproxylistnet.WebRequest")
    def test_text_fallback_preserves_scheme(self, mock_wr):
        from fetcher.sources.freeproxylistnet import FreeProxyListNetFetcher
        text = ("socks4://1.2.3.4:1080 socks5://5.6.7.8:1081 "
                "9.9.9.9:8080 sk4://4.4.4.4:1082")
        mock_wr.return_value.get.return_value = _make_response(
            tree=None, text=text)
        result = list(FreeProxyListNetFetcher().fetch())
        assert result == [
            "9.9.9.9:8080",
            "socks5://5.6.7.8:1081",
            "socks4://1.2.3.4:1080",
            "socks4://4.4.4.4:1082",
        ]


# --------------- ProxyListOrg ---------------

class TestProxyListOrgFetcher(object):

    @staticmethod
    def _enc(proxy):
        return base64.b64encode(proxy.encode("utf-8")).decode("utf-8")

    @patch("fetcher.sources.proxylistorg.sleep", return_value=None)
    @patch("fetcher.sources.proxylistorg.WebRequest")
    def test_fetch(self, mock_wr, mock_sleep):
        from fetcher.sources.proxylistorg import ProxyListOrgFetcher
        text = "Proxy('%s') Proxy('%s')" % (
            self._enc("1.2.3.4:8080"), self._enc("5.6.7.8:3128"))
        mock_wr.return_value.get.return_value = _make_response(text=text)
        result = list(ProxyListOrgFetcher().fetch())
        assert "1.2.3.4:8080" in result
        assert "5.6.7.8:3128" in result

    @patch("fetcher.sources.proxylistorg.sleep", return_value=None)
    @patch("fetcher.sources.proxylistorg.WebRequest")
    def test_fetch_dedup(self, mock_wr, mock_sleep):
        from fetcher.sources.proxylistorg import ProxyListOrgFetcher
        item = self._enc("1.2.3.4:8080")
        text = "Proxy('%s') Proxy('%s')" % (item, item)
        mock_wr.return_value.get.return_value = _make_response(text=text)
        result = list(ProxyListOrgFetcher().fetch())
        assert result.count("1.2.3.4:8080") == 1

    @patch("fetcher.sources.proxylistorg.sleep", return_value=None)
    @patch("fetcher.sources.proxylistorg.WebRequest")
    def test_bad_base64_skipped(self, mock_wr, mock_sleep):
        from fetcher.sources.proxylistorg import ProxyListOrgFetcher
        # 非法 base64 与解码后非 ip:port 的内容都应跳过
        text = "Proxy('!!!') Proxy('%s')" % self._enc("not-a-proxy")
        mock_wr.return_value.get.return_value = _make_response(text=text)
        assert list(ProxyListOrgFetcher().fetch()) == []

    @patch("fetcher.sources.proxylistorg.sleep", return_value=None)
    @patch("fetcher.sources.proxylistorg.WebRequest")
    def test_empty_response_returns_empty(self, mock_wr, mock_sleep):
        from fetcher.sources.proxylistorg import ProxyListOrgFetcher
        mock_wr.return_value.get.return_value = _make_response(text="")
        assert list(ProxyListOrgFetcher().fetch()) == []

    @patch("fetcher.sources.proxylistorg.sleep", return_value=None)
    @patch("fetcher.sources.proxylistorg.WebRequest")
    def test_exception_does_not_raise(self, mock_wr, mock_sleep):
        from fetcher.sources.proxylistorg import ProxyListOrgFetcher
        mock_wr.return_value.get.side_effect = RuntimeError("boom")
        assert list(ProxyListOrgFetcher().fetch()) == []


# --------------- FreeProxyListCc ---------------

class TestFreeProxyListCcFetcher(object):

    @patch("fetcher.sources.freeproxylistcc.sleep", return_value=None)
    @patch("fetcher.sources.freeproxylistcc.WebRequest")
    def test_fetch(self, mock_wr, mock_sleep):
        from fetcher.sources.freeproxylistcc import FreeProxyListCcFetcher
        html = ('<tr><td>1.2.3.4</td><td>8080</td></tr>'
                '<tr><td>5.6.7.8</td><td>3128</td></tr>')
        mock_wr.return_value.get.return_value = _make_response(text=html)
        result = list(FreeProxyListCcFetcher().fetch())
        assert "1.2.3.4:8080" in result
        assert "5.6.7.8:3128" in result

    @patch("fetcher.sources.freeproxylistcc.sleep", return_value=None)
    @patch("fetcher.sources.freeproxylistcc.WebRequest")
    def test_fetch_dedup(self, mock_wr, mock_sleep):
        from fetcher.sources.freeproxylistcc import FreeProxyListCcFetcher
        html = '<tr><td>1.2.3.4</td><td>8080</td></tr>'
        mock_wr.return_value.get.return_value = _make_response(text=html)
        result = list(FreeProxyListCcFetcher().fetch())
        assert result.count("1.2.3.4:8080") == 1

    @patch("fetcher.sources.freeproxylistcc.sleep", return_value=None)
    @patch("fetcher.sources.freeproxylistcc.WebRequest")
    def test_empty_response_returns_empty(self, mock_wr, mock_sleep):
        from fetcher.sources.freeproxylistcc import FreeProxyListCcFetcher
        mock_wr.return_value.get.return_value = _make_response(text="")
        assert list(FreeProxyListCcFetcher().fetch()) == []

    @patch("fetcher.sources.freeproxylistcc.sleep", return_value=None)
    @patch("fetcher.sources.freeproxylistcc.WebRequest")
    def test_exception_does_not_raise(self, mock_wr, mock_sleep):
        from fetcher.sources.freeproxylistcc import FreeProxyListCcFetcher
        mock_wr.return_value.get.side_effect = RuntimeError("boom")
        assert list(FreeProxyListCcFetcher().fetch()) == []

    @patch("fetcher.sources.freeproxylistcc.sleep", return_value=None)
    @patch("fetcher.sources.freeproxylistcc.WebRequest")
    def test_three_pages_and_sleep(self, mock_wr, mock_sleep):
        from fetcher.sources.freeproxylistcc import FreeProxyListCcFetcher
        mock_wr.return_value.get.return_value = _make_response(text="")
        list(FreeProxyListCcFetcher().fetch())
        assert mock_wr.return_value.get.call_count == 3
        assert mock_sleep.call_count == 2


# --------------- ProxyTools ---------------

class TestProxyToolsFetcher(object):

    @staticmethod
    def _table(rows):
        html = "<table><tr><th>IP</th><th>Port</th></tr>"
        for ip, port in rows:
            html += "<tr><td>%s</td><td>%s</td></tr>" % (ip, port)
        html += "</table>"
        return etree.HTML(html)

    @staticmethod
    def _typed_table(rows):
        html = "<table><tr><th>IP</th><th>Port</th><th>Type</th></tr>"
        for ip, port, protocol in rows:
            html += ("<tr><td>%s</td><td>%s</td>"
                     "<td>%s</td></tr>" % (ip, port, protocol))
        html += "</table>"
        return etree.HTML(html)

    @staticmethod
    def _set_http_response(mock_wr, tree=None):
        """HTTP 页返回给定 tree, /proxy/socks 返回空响应, 避免请求间互相污染"""
        def side_effect(url, **kwargs):
            if url.endswith("/proxy/socks"):
                return _make_response()
            return _make_response(tree=tree)

        mock_wr.return_value.get.side_effect = side_effect

    @patch("fetcher.sources.proxytools.sleep", return_value=None)
    @patch("fetcher.sources.proxytools.WebRequest")
    def test_fetch_real_port(self, mock_wr, mock_sleep):
        from fetcher.sources.proxytools import ProxyToolsFetcher
        tree = self._table([("1.2.3.4", "8080"), ("5.6.7.8", "3128")])
        self._set_http_response(mock_wr, tree)
        result = list(ProxyToolsFetcher().fetch())
        _assert_valid_proxies(result)
        assert result == ["1.2.3.4:8080", "5.6.7.8:3128"]

    @patch("fetcher.sources.proxytools.sleep", return_value=None)
    @patch("fetcher.sources.proxytools.WebRequest")
    def test_missing_port_row_skipped(self, mock_wr, mock_sleep):
        """端口位置是“显示端口”时不应硬编码 80, 直接跳过"""
        from fetcher.sources.proxytools import ProxyToolsFetcher
        tree = self._table([("1.2.3.4", "显示端口"), ("5.6.7.8", "3128")])
        self._set_http_response(mock_wr, tree)
        result = list(ProxyToolsFetcher().fetch())
        assert "1.2.3.4:80" not in result
        assert "1.2.3.4:8080" not in result
        assert result == ["5.6.7.8:3128"]

    @patch("fetcher.sources.proxytools.sleep", return_value=None)
    @patch("fetcher.sources.proxytools.WebRequest")
    def test_fetch_dedup(self, mock_wr, mock_sleep):
        from fetcher.sources.proxytools import ProxyToolsFetcher
        tree = self._table([("1.2.3.4", "8080")])
        self._set_http_response(mock_wr, tree)
        result = list(ProxyToolsFetcher().fetch())
        assert result == ["1.2.3.4:8080"]

    @patch("fetcher.sources.proxytools.sleep", return_value=None)
    @patch("fetcher.sources.proxytools.WebRequest")
    def test_none_tree_returns_empty(self, mock_wr, mock_sleep):
        from fetcher.sources.proxytools import ProxyToolsFetcher
        self._set_http_response(mock_wr, None)
        assert list(ProxyToolsFetcher().fetch()) == []

    @patch("fetcher.sources.proxytools.sleep", return_value=None)
    @patch("fetcher.sources.proxytools.WebRequest")
    def test_exception_does_not_raise(self, mock_wr, mock_sleep):
        from fetcher.sources.proxytools import ProxyToolsFetcher
        mock_wr.return_value.get.side_effect = RuntimeError("boom")
        assert list(ProxyToolsFetcher().fetch()) == []

    @patch("fetcher.sources.proxytools.sleep", return_value=None)
    @patch("fetcher.sources.proxytools.WebRequest")
    def test_eight_pages_and_socks_page(self, mock_wr, mock_sleep):
        from fetcher.sources.proxytools import ProxyToolsFetcher
        mock_wr.return_value.get.return_value = _make_response(tree=None)
        list(ProxyToolsFetcher().fetch())
        assert mock_wr.return_value.get.call_count == 9
        assert mock_sleep.call_count == 8
        urls = [call[0][0]
                for call in mock_wr.return_value.get.call_args_list]
        assert urls == [
            "https://cn.proxy-tools.com/proxy",
            "https://cn.proxy-tools.com/proxy?page=2",
            "https://cn.proxy-tools.com/proxy?page=3",
            "https://cn.proxy-tools.com/proxy?page=4",
            "https://cn.proxy-tools.com/proxy?page=5",
            "https://cn.proxy-tools.com/proxy?page=6",
            "https://cn.proxy-tools.com/proxy?page=7",
            "https://cn.proxy-tools.com/proxy?page=8",
            "https://cn.proxy-tools.com/proxy/socks",
        ]

    @patch("fetcher.sources.proxytools.sleep", return_value=None)
    @patch("fetcher.sources.proxytools.WebRequest")
    def test_socks_page_protocol_column(self, mock_wr, mock_sleep):
        from fetcher.sources.proxytools import ProxyToolsFetcher
        http_tree = self._table([("1.2.3.4", "8080"), ("16.0.0.1", "1086")])
        socks_tree = self._typed_table([
            ("10.0.0.1", "1080", "SOCKS5"),
            ("11.0.0.1", "1081", "SOCKS4"),
            ("12.0.0.1", "1082", "HTTP"),
            ("13.0.0.1", "1083", "HTTPS"),
            ("14.0.0.1", "1084", "HTTP, SOCKS4, SOCKS5"),
            ("15.0.0.1", "1085", "SOCKS4, SOCKS5"),
            ("16.0.0.1", "1086", "SOCKS5"),
            ("17.0.0.1", "1087", "SK4"),
            ("18.0.0.1", "1088", "socks5h"),
        ])

        def side_effect(url, **kwargs):
            if url.endswith("/proxy/socks"):
                return _make_response(tree=socks_tree)
            return _make_response(tree=http_tree)

        mock_wr.return_value.get.side_effect = side_effect
        result = list(ProxyToolsFetcher().fetch())
        _assert_valid_proxies(result)
        assert "1.2.3.4:8080" in result
        assert "socks5://10.0.0.1:1080" in result
        assert "socks4://11.0.0.1:1081" in result
        assert "12.0.0.1:1082" in result
        assert "13.0.0.1:1083" in result
        assert "socks4://17.0.0.1:1087" in result
        assert "socks5://18.0.0.1:1088" in result
        # 同一行含多协议时全部输出, 顺序 HTTP -> SOCKS5 -> SOCKS4
        assert result.index("14.0.0.1:1084") < result.index("socks5://14.0.0.1:1084")
        assert result.index("socks5://14.0.0.1:1084") < result.index("socks4://14.0.0.1:1084")
        assert "15.0.0.1:1085" not in result
        assert "socks4://15.0.0.1:1085" in result
        assert "socks5://15.0.0.1:1085" in result
        # 同一 ip:port 的 HTTP 候选排在 SOCKS 候选之前(框架先到先得)
        assert result.index("16.0.0.1:1086") < result.index("socks5://16.0.0.1:1086")

    @patch("fetcher.sources.proxytools.sleep", return_value=None)
    @patch("fetcher.sources.proxytools.WebRequest")
    def test_socks_failure_keeps_http(self, mock_wr, mock_sleep):
        from fetcher.sources.proxytools import ProxyToolsFetcher
        http_tree = self._table([("1.2.3.4", "8080")])

        def side_effect(url, **kwargs):
            if url.endswith("/proxy/socks"):
                raise RuntimeError("socks page down")
            return _make_response(tree=http_tree)

        mock_wr.return_value.get.side_effect = side_effect
        result = list(ProxyToolsFetcher().fetch())
        assert result == ["1.2.3.4:8080"]


# --------------- Qiyunip ---------------

class TestQiyunipFetcher(object):

    @staticmethod
    def _table(rows):
        html = "<table><tr><th>IP</th><th>PORT</th><th>匿名度</th></tr>"
        for ip, port in rows:
            html += "<tr><th>%s</th><th>%s</th><th>高匿</th></tr>" % (ip, port)
        html += "</table>"
        return etree.HTML(html)

    @staticmethod
    def _typed_table(rows):
        html = ("<table><tr><th>IP</th><th>PORT</th><th>匿名度</th>"
                "<th>类型</th></tr>")
        for ip, port, protocol in rows:
            html += ("<tr><th>%s</th><th>%s</th><th>高匿</th>"
                     "<th>%s</th></tr>" % (ip, port, protocol))
        html += "</table>"
        return etree.HTML(html)

    @patch("fetcher.sources.qiyunip.WebRequest")
    def test_fetch(self, mock_wr):
        from fetcher.sources.qiyunip import QiyunipFetcher
        tree = self._table([("1.2.3.4", "8080"), ("5.6.7.8", "3128")])
        mock_wr.return_value.get.return_value = _make_response(tree=tree)
        result = list(QiyunipFetcher().fetch())
        _assert_valid_proxies(result)
        assert "1.2.3.4:8080" in result
        assert "5.6.7.8:3128" in result

    @patch("fetcher.sources.qiyunip.WebRequest")
    def test_type_column_http_and_socks(self, mock_wr):
        from fetcher.sources.qiyunip import QiyunipFetcher
        tree = self._typed_table([
            ("1.2.3.4", "8080", "http"),
            ("5.6.7.8", "1081", "https"),
            ("9.9.9.9", "1082", "socks4"),
            ("10.0.0.1", "1083", "socks5"),
            ("11.0.0.1", "1084", "HTTP, SOCKS4, SOCKS5"),
            ("12.0.0.1", "1085", "SK4"),
            ("13.0.0.1", "1086", "socks5h"),
        ])
        mock_wr.return_value.get.return_value = _make_response(tree=tree)
        result = list(QiyunipFetcher().fetch())
        _assert_valid_proxies(result)
        assert "1.2.3.4:8080" in result
        assert "5.6.7.8:1081" in result
        assert "socks4://9.9.9.9:1082" in result
        assert "socks5://10.0.0.1:1083" in result
        assert "socks4://12.0.0.1:1085" in result
        assert "socks5://13.0.0.1:1086" in result
        assert result.index("11.0.0.1:1084") < result.index("socks5://11.0.0.1:1084")
        assert result.index("socks5://11.0.0.1:1084") < result.index("socks4://11.0.0.1:1084")

    @patch("fetcher.sources.qiyunip.WebRequest")
    def test_only_single_free_list_request(self, mock_wr):
        """该源无免费 socks 页面/参数, 不应伪造额外请求"""
        from fetcher.sources.qiyunip import QiyunipFetcher
        mock_wr.return_value.get.return_value = _make_response(tree=None)
        assert list(QiyunipFetcher().fetch()) == []
        assert mock_wr.return_value.get.call_count == 1
        assert mock_wr.return_value.get.call_args[0][0] == \
            QiyunipFetcher.url

    @patch("fetcher.sources.qiyunip.WebRequest")
    def test_fetch_dedup(self, mock_wr):
        from fetcher.sources.qiyunip import QiyunipFetcher
        tree = self._table([("1.2.3.4", "8080"), ("1.2.3.4", "8080")])
        mock_wr.return_value.get.return_value = _make_response(tree=tree)
        result = list(QiyunipFetcher().fetch())
        assert result.count("1.2.3.4:8080") == 1

    @patch("fetcher.sources.qiyunip.WebRequest")
    def test_none_tree_returns_empty(self, mock_wr):
        from fetcher.sources.qiyunip import QiyunipFetcher
        mock_wr.return_value.get.return_value = _make_response(tree=None)
        assert list(QiyunipFetcher().fetch()) == []

    @patch("fetcher.sources.qiyunip.WebRequest")
    def test_exception_does_not_raise(self, mock_wr):
        from fetcher.sources.qiyunip import QiyunipFetcher
        mock_wr.return_value.get.side_effect = RuntimeError("boom")
        assert list(QiyunipFetcher().fetch()) == []


# --------------- Qydaili ---------------

class TestQydailiFetcher(object):

    @patch("fetcher.sources.qydaili.sleep", return_value=None)
    @patch("fetcher.sources.qydaili.WebRequest")
    def test_fetch(self, mock_wr, mock_sleep):
        from fetcher.sources.qydaili import QydailiFetcher
        html = ('<tr><td class="x">1.2.3.4</td><td class="y">8080</td></tr>'
                '<tr><td class="x">5.6.7.8</td><td class="y">3128</td></tr>')
        mock_wr.return_value.get.return_value = _make_response(text=html)
        result = list(QydailiFetcher().fetch())
        _assert_valid_proxies(result)
        assert "1.2.3.4:8080" in result
        assert "5.6.7.8:3128" in result

    @patch("fetcher.sources.qydaili.sleep", return_value=None)
    @patch("fetcher.sources.qydaili.WebRequest")
    def test_fetch_dedup(self, mock_wr, mock_sleep):
        from fetcher.sources.qydaili import QydailiFetcher
        html = '<tr><td>1.2.3.4</td><td>8080</td></tr>'
        mock_wr.return_value.get.return_value = _make_response(text=html)
        result = list(QydailiFetcher().fetch())
        assert result.count("1.2.3.4:8080") == 1

    @patch("fetcher.sources.qydaili.sleep", return_value=None)
    @patch("fetcher.sources.qydaili.WebRequest")
    def test_empty_response_returns_empty(self, mock_wr, mock_sleep):
        from fetcher.sources.qydaili import QydailiFetcher
        mock_wr.return_value.get.return_value = _make_response(text="")
        assert list(QydailiFetcher().fetch()) == []

    @patch("fetcher.sources.qydaili.sleep", return_value=None)
    @patch("fetcher.sources.qydaili.WebRequest")
    def test_exception_does_not_raise(self, mock_wr, mock_sleep):
        from fetcher.sources.qydaili import QydailiFetcher
        mock_wr.return_value.get.side_effect = RuntimeError("boom")
        assert list(QydailiFetcher().fetch()) == []


# --------------- Proxy5 ---------------

class TestProxy5Fetcher(object):

    @staticmethod
    def _table(rows):
        html = "<table><tr><th>IP</th><th>Port</th></tr>"
        for ip, port in rows:
            html += "<tr><td><strong>%s</strong></td><td>%s</td></tr>" % (ip, port)
        html += "</table>"
        return etree.HTML(html)

    @staticmethod
    def _protocol_table(rows):
        html = "<table><tr><th>IP</th><th>Port</th><th>Protocols</th></tr>"
        for ip, port, protocols in rows:
            html += ('<tr><td class="proxy-ip">%s</td><td>%s</td>'
                     '<td>%s</td></tr>' % (ip, port, protocols))
        html += "</table>"
        return etree.HTML(html)

    @patch("fetcher.sources.proxy5.WebRequest")
    def test_fetch(self, mock_wr):
        from fetcher.sources.proxy5 import Proxy5Fetcher
        tree = self._table([("1.2.3.4", "8080"), ("5.6.7.8", "3128")])
        mock_wr.return_value.get.return_value = _make_response(tree=tree)
        result = list(Proxy5Fetcher().fetch())
        _assert_valid_proxies(result)
        assert result == ["1.2.3.4:8080", "5.6.7.8:3128"]

    @patch("fetcher.sources.proxy5.WebRequest")
    def test_protocol_column_http_and_socks(self, mock_wr):
        from fetcher.sources.proxy5 import Proxy5Fetcher
        tree = self._protocol_table([
            ("1.2.3.4", "1080", "HTTP"),
            ("5.6.7.8", "1081", "HTTPS"),
            ("9.9.9.9", "1082", "SOCKS4"),
            ("10.0.0.1", "1083", "SOCKS5"),
            ("11.0.0.1", "1084", "HTTP, HTTPS"),
            ("12.0.0.1", "1085", "HTTP, SOCKS4, SOCKS5"),
            ("13.0.0.1", "1086", "SOCKS4, SOCKS5"),
            ("14.0.0.1", "1087", "SK4"),
            ("15.0.0.1", "1088", "socks5h"),
            ("16.0.0.1", "1089", "socks4a"),
        ])
        mock_wr.return_value.get.return_value = _make_response(tree=tree)
        result = list(Proxy5Fetcher().fetch())
        _assert_valid_proxies(result)
        assert "1.2.3.4:1080" in result
        assert "5.6.7.8:1081" in result
        assert "11.0.0.1:1084" in result
        assert "socks4://9.9.9.9:1082" in result
        assert "socks5://10.0.0.1:1083" in result
        assert "socks4://14.0.0.1:1087" in result
        assert "socks5://15.0.0.1:1088" in result
        assert "socks4://16.0.0.1:1089" in result
        # 多协议组合全部输出, 顺序 HTTP -> SOCKS5 -> SOCKS4
        assert result.index("12.0.0.1:1085") < result.index("socks5://12.0.0.1:1085")
        assert result.index("socks5://12.0.0.1:1085") < result.index("socks4://12.0.0.1:1085")
        assert "13.0.0.1:1086" not in result
        assert "socks5://13.0.0.1:1086" in result
        assert "socks4://13.0.0.1:1086" in result
        # 单页解析, 不额外请求
        assert mock_wr.return_value.get.call_count == 1
        assert mock_wr.return_value.get.call_args[0][0] == \
            "https://proxy5.net/cn/free-proxy"

    @patch("fetcher.sources.proxy5.WebRequest")
    def test_fetch_dedup(self, mock_wr):
        from fetcher.sources.proxy5 import Proxy5Fetcher
        tree = self._table([("1.2.3.4", "8080"), ("1.2.3.4", "8080")])
        mock_wr.return_value.get.return_value = _make_response(tree=tree)
        result = list(Proxy5Fetcher().fetch())
        assert result.count("1.2.3.4:8080") == 1

    @patch("fetcher.sources.proxy5.WebRequest")
    def test_none_tree_returns_empty(self, mock_wr):
        from fetcher.sources.proxy5 import Proxy5Fetcher
        mock_wr.return_value.get.return_value = _make_response(tree=None)
        assert list(Proxy5Fetcher().fetch()) == []

    @patch("fetcher.sources.proxy5.WebRequest")
    def test_exception_does_not_raise(self, mock_wr):
        from fetcher.sources.proxy5 import Proxy5Fetcher
        mock_wr.return_value.get.side_effect = RuntimeError("boom")
        assert list(Proxy5Fetcher().fetch()) == []
