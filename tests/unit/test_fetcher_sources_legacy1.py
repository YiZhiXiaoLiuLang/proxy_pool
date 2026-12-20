# -*- coding: utf-8 -*-
"""
-------------------------------------------------
   File Name：     test_fetcher_sources_legacy1.py
   Description :   legacy1 组各代理源 fetcher 测试
   Author :        JHao
   date：          2026/11/21
-------------------------------------------------
   Change Activity:
                   2026/11/21: 新增 legacy1 组代理源测试
                   2026/12/19: 适配各源 socks4/socks5 规则, 补充 socks mock 测试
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


def _html_table(rows, has_header=False):
    """快速生成 HTML table 字符串"""
    html = "<table>"
    if has_header:
        html += "<tr><th>IP</th><th>Port</th></tr>"
    for ip, port in rows:
        html += "<tr><td>%s</td><td>%s</td></tr>" % (ip, port)
    html += "</table>"
    return html


def _assert_valid_proxies(proxies):
    """验证所有 proxy 为字符串且符合 ip:port 或 socks4://ip:port / socks5://ip:port 格式"""
    pattern = re.compile(
        r'^(?:(?:socks4|socks5)://)?'
        r'\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3}:\d{2,5}$')
    for p in proxies:
        assert isinstance(p, str), "proxy is not str: %r" % (p,)
        assert pattern.match(p), "Invalid proxy format: %s" % p


def _goubanjia_port_code(port):
    """按 goubanjia 的 port class 编码规则生成端口 class 后缀"""
    return ''.join(chr(ord('A') + int(d)) for d in str(port * 8))


def _goubanjia_row(ip, port, extra_cells=""):
    """生成狗搬家混淆 IP + 端口编码的表格行"""
    return (
        '<tr><td class="ip"><span>%s</span>'
        '<span style="display:none">9</span><span>:</span>'
        '<span class="port %s">0000</span></td>%s</tr>'
        % (ip, _goubanjia_port_code(port), extra_cells))


def _goubanjia_table(*rows):
    return '<table>%s</table>' % ''.join(rows)


FETCHER_CLASSES = [
    ("fetcher.sources.coderbusy", "CoderBusyFetcher"),
    ("fetcher.sources.iphai", "IphaiFetcher"),
    ("fetcher.sources.xicidaili", "XicidailiFetcher"),
    ("fetcher.sources.data5u", "Data5uFetcher"),
    ("fetcher.sources.goubanjia", "GoubanjiaFetcher"),
    ("fetcher.sources.spysone", "SpysOneFetcher"),
    ("fetcher.sources.webanetlabs", "WebanetlabsFetcher"),
    ("fetcher.sources.aliveproxy", "AliveProxyFetcher"),
]


# --------------- 接口约定测试 ---------------

class TestFetcherInterface(object):
    """所有 fetcher 的接口约定"""

    def test_all_fetchers_have_name_url_enabled(self):
        for module_path, class_name in FETCHER_CLASSES:
            module = __import__(module_path, fromlist=[class_name])
            cls = getattr(module, class_name)
            assert cls.name, "%s missing name" % class_name
            assert cls.url, "%s missing url" % class_name
            assert hasattr(cls, 'enabled'), "%s missing enabled" % class_name

    def test_all_fetchers_subclass_base(self):
        for module_path, class_name in FETCHER_CLASSES:
            module = __import__(module_path, fromlist=[class_name])
            cls = getattr(module, class_name)
            assert issubclass(cls, BaseFetcher), "%s not subclass of BaseFetcher" % class_name

    def test_all_fetchers_have_fetch_method(self):
        for module_path, class_name in FETCHER_CLASSES:
            module = __import__(module_path, fromlist=[class_name])
            cls = getattr(module, class_name)
            assert hasattr(cls, 'fetch'), "%s missing fetch method" % class_name

    def test_names_are_unique_and_enabled_flags(self):
        expected = {
            "coderbusy": True,
            "iphai": True,
            "xicidaili": True,
            "data5u": True,
            "goubanjia": True,
            "spysone": True,
            "webanetlabs": True,
            "aliveproxy": True,
        }
        names = []
        for module_path, class_name in FETCHER_CLASSES:
            module = __import__(module_path, fromlist=[class_name])
            cls = getattr(module, class_name)
            names.append(cls.name)
            assert expected[cls.name] is bool(cls.enabled)
        assert len(names) == len(set(names))


# --------------- 各 fetcher 逻辑测试 ---------------

class TestCoderBusyFetcher(object):

    @patch("fetcher.sources.coderbusy.WebRequest")
    def test_fetch(self, mock_wr):
        from fetcher.sources.coderbusy import CoderBusyFetcher
        html = _html_table([("1.2.3.4", "8080"), ("5.6.7.8", "3128")],
                           has_header=True)
        mock_wr.return_value.get.return_value = _make_response(
            text="", tree=etree.HTML(html))
        result = list(CoderBusyFetcher().fetch())
        assert "1.2.3.4:8080" in result
        assert "5.6.7.8:3128" in result
        _assert_valid_proxies(result)

    @patch("fetcher.sources.coderbusy.WebRequest")
    def test_fetch_text_fallback_and_dedup(self, mock_wr):
        from fetcher.sources.coderbusy import CoderBusyFetcher
        mock_wr.return_value.get.return_value = _make_response(
            text="1.2.3.4:8080\n1.2.3.4:8080\n5.6.7.8:3128", tree=None)
        result = list(CoderBusyFetcher().fetch())
        assert result.count("1.2.3.4:8080") == 1
        assert "5.6.7.8:3128" in result

    @patch("fetcher.sources.coderbusy.WebRequest")
    def test_socks_type_column_and_multi_protocol(self, mock_wr):
        from fetcher.sources.coderbusy import CoderBusyFetcher
        html = (
            '<table>'
            '<tr><td>1.2.3.4</td><td>1080</td><td>SOCKS5</td></tr>'
            '<tr><td>5.6.7.8</td><td>1081</td><td>sk4</td></tr>'
            '<tr><td>8.8.8.8</td><td>1082</td><td>socks4a</td></tr>'
            '<tr><td>7.7.7.7</td><td>1083</td><td>socks5h</td></tr>'
            '<tr><td>9.9.9.9</td><td>8080</td><td>HTTP, SOCKS4, SOCKS5</td></tr>'
            '</table>')
        mock_wr.return_value.get.return_value = _make_response(
            text="", tree=etree.HTML(html))
        result = list(CoderBusyFetcher().fetch())
        assert "socks5://1.2.3.4:1080" in result
        assert "socks4://5.6.7.8:1081" in result
        assert "socks4://8.8.8.8:1082" in result
        assert "socks5://7.7.7.7:1083" in result
        assert "9.9.9.9:8080" in result
        assert "socks5://9.9.9.9:8080" in result
        assert "socks4://9.9.9.9:8080" in result
        # 同一 ip:port 的混合协议: HTTP -> SOCKS5 -> SOCKS4
        assert result.index("9.9.9.9:8080") < result.index("socks5://9.9.9.9:8080")
        assert result.index("socks5://9.9.9.9:8080") < result.index("socks4://9.9.9.9:8080")
        _assert_valid_proxies(result)
        assert mock_wr.return_value.get.call_count == 1

    @patch("fetcher.sources.coderbusy.WebRequest")
    def test_scheme_text_fallback(self, mock_wr):
        from fetcher.sources.coderbusy import CoderBusyFetcher
        mock_wr.return_value.get.return_value = _make_response(
            text="socks5://1.2.3.4:1080 sk4://5.6.7.8:1081 9.9.9.9:8080",
            tree=None)
        result = list(CoderBusyFetcher().fetch())
        assert "socks5://1.2.3.4:1080" in result
        assert "socks4://5.6.7.8:1081" in result
        assert "9.9.9.9:8080" in result
        _assert_valid_proxies(result)

    @patch("fetcher.sources.coderbusy.WebRequest")
    def test_empty_response_returns_empty(self, mock_wr):
        from fetcher.sources.coderbusy import CoderBusyFetcher
        mock_wr.return_value.get.return_value = _make_response(text="", tree=None)
        assert list(CoderBusyFetcher().fetch()) == []

    @patch("fetcher.sources.coderbusy.WebRequest")
    def test_exception_does_not_raise(self, mock_wr):
        from fetcher.sources.coderbusy import CoderBusyFetcher
        mock_wr.return_value.get.side_effect = RuntimeError("boom")
        assert list(CoderBusyFetcher().fetch()) == []


class TestIphaiFetcher(object):

    @patch("fetcher.sources.iphai.sleep", return_value=None)
    @patch("fetcher.sources.iphai.WebRequest")
    def test_fetch_all_pages(self, mock_wr, mock_sleep):
        from fetcher.sources.iphai import IphaiFetcher
        html = ('<tr><td>1.2.3.4</td><td>8080</td></tr>'
                '<tr><td>5.6.7.8</td><td>3128</td></tr>')
        mock_wr.return_value.get.return_value = _make_response(text=html)
        result = list(IphaiFetcher().fetch())
        assert "1.2.3.4:8080" in result
        assert "5.6.7.8:3128" in result
        _assert_valid_proxies(result)
        # 四个页面, 页面之间 sleep 3 次
        assert mock_wr.return_value.get.call_count == 4
        assert mock_sleep.call_count == 3
        for call in mock_sleep.call_args_list:
            assert call[0][0] == 2

    @patch("fetcher.sources.iphai.sleep", return_value=None)
    @patch("fetcher.sources.iphai.WebRequest")
    def test_dedup_across_pages(self, mock_wr, mock_sleep):
        from fetcher.sources.iphai import IphaiFetcher
        html = '<tr><td>1.2.3.4</td><td>8080</td></tr>'
        mock_wr.return_value.get.return_value = _make_response(text=html)
        result = list(IphaiFetcher().fetch())
        assert result.count("1.2.3.4:8080") == 1

    @patch("fetcher.sources.iphai.sleep", return_value=None)
    @patch("fetcher.sources.iphai.WebRequest")
    def test_socks_type_column_and_multi_protocol(self, mock_wr, mock_sleep):
        from fetcher.sources.iphai import IphaiFetcher
        html = (
            '<tr><td>1.2.3.4</td><td>1080</td><td>高匿</td><td>SOCKS5</td></tr>'
            '<tr><td>5.6.7.8</td><td>1081</td><td>高匿</td><td>sk4</td></tr>'
            '<tr><td>8.8.8.8</td><td>1082</td><td>高匿</td><td>socks4a</td></tr>'
            '<tr><td>7.7.7.7</td><td>1083</td><td>高匿</td><td>socks5h</td></tr>'
            '<tr><td>9.9.9.9</td><td>8080</td><td>高匿</td><td>HTTP/HTTPS/SOCKS4/SOCKS5</td></tr>')
        mock_wr.return_value.get.return_value = _make_response(text=html)
        result = list(IphaiFetcher().fetch())
        assert "socks5://1.2.3.4:1080" in result
        assert "socks4://5.6.7.8:1081" in result
        assert "socks4://8.8.8.8:1082" in result
        assert "socks5://7.7.7.7:1083" in result
        assert "9.9.9.9:8080" in result
        assert "socks5://9.9.9.9:8080" in result
        assert "socks4://9.9.9.9:8080" in result
        assert result.index("9.9.9.9:8080") < result.index("socks5://9.9.9.9:8080")
        assert result.index("socks5://9.9.9.9:8080") < result.index("socks4://9.9.9.9:8080")
        _assert_valid_proxies(result)
        assert mock_wr.return_value.get.call_count == 4
        assert mock_sleep.call_count == 3

    @patch("fetcher.sources.iphai.sleep", return_value=None)
    @patch("fetcher.sources.iphai.WebRequest")
    def test_scheme_text_fallback(self, mock_wr, mock_sleep):
        from fetcher.sources.iphai import IphaiFetcher
        mock_wr.return_value.get.return_value = _make_response(
            text="socks5h://1.2.3.4:1080 socks4a://5.6.7.8:1081 9.9.9.9:8080")
        result = list(IphaiFetcher().fetch())
        assert "socks5://1.2.3.4:1080" in result
        assert "socks4://5.6.7.8:1081" in result
        assert "9.9.9.9:8080" in result
        _assert_valid_proxies(result)

    @patch("fetcher.sources.iphai.sleep", return_value=None)
    @patch("fetcher.sources.iphai.WebRequest")
    def test_only_free_pages_requested(self, mock_wr, mock_sleep):
        from fetcher.sources.iphai import IphaiFetcher
        mock_wr.return_value.get.return_value = _make_response(text="")
        assert list(IphaiFetcher().fetch()) == []
        called_urls = [call[0][0] for call in mock_wr.return_value.get.call_args_list]
        assert called_urls == IphaiFetcher.urls
        assert not any("socks" in url for url in called_urls)
        assert mock_sleep.call_count == 3

    @patch("fetcher.sources.iphai.sleep", return_value=None)
    @patch("fetcher.sources.iphai.WebRequest")
    def test_empty_response_returns_empty(self, mock_wr, mock_sleep):
        from fetcher.sources.iphai import IphaiFetcher
        mock_wr.return_value.get.return_value = _make_response(text="")
        assert list(IphaiFetcher().fetch()) == []

    @patch("fetcher.sources.iphai.sleep", return_value=None)
    @patch("fetcher.sources.iphai.WebRequest")
    def test_exception_does_not_raise(self, mock_wr, mock_sleep):
        from fetcher.sources.iphai import IphaiFetcher
        mock_wr.return_value.get.side_effect = RuntimeError("boom")
        assert list(IphaiFetcher().fetch()) == []


class TestXicidailiFetcher(object):

    @patch("fetcher.sources.xicidaili.sleep", return_value=None)
    @patch("fetcher.sources.xicidaili.WebRequest")
    def test_fetch_skips_country_column(self, mock_wr, mock_sleep):
        from fetcher.sources.xicidaili import XicidailiFetcher
        html = ('<table id="ip_list">'
                '<tr><th>国家</th><th>IP</th><th>端口</th></tr>'
                '<tr><td>中国</td><td>1.2.3.4</td><td>8080</td><td>北京</td></tr>'
                '<tr><td>美国</td><td>5.6.7.8</td><td>3128</td><td>洛杉矶</td></tr>'
                '</table>')
        mock_wr.return_value.get.return_value = _make_response(
            text="", tree=etree.HTML(html))
        result = list(XicidailiFetcher().fetch())
        assert "1.2.3.4:8080" in result
        assert "5.6.7.8:3128" in result
        assert not any("中国" in p for p in result)
        _assert_valid_proxies(result)

    @patch("fetcher.sources.xicidaili.sleep", return_value=None)
    @patch("fetcher.sources.xicidaili.WebRequest")
    def test_dedup_across_pages(self, mock_wr, mock_sleep):
        from fetcher.sources.xicidaili import XicidailiFetcher
        html = ('<table id="ip_list">'
                '<tr><th>IP</th><th>端口</th></tr>'
                '<tr><td>1.2.3.4</td><td>8080</td></tr>'
                '</table>')
        mock_wr.return_value.get.return_value = _make_response(
            text="", tree=etree.HTML(html))
        result = list(XicidailiFetcher().fetch())
        assert result.count("1.2.3.4:8080") == 1
        assert mock_sleep.call_count == 1

    @patch("fetcher.sources.xicidaili.sleep", return_value=None)
    @patch("fetcher.sources.xicidaili.WebRequest")
    def test_socks_type_column_and_aliases(self, mock_wr, mock_sleep):
        from fetcher.sources.xicidaili import XicidailiFetcher
        html = ('<table id="ip_list">'
                '<tr><th>国家</th><th>IP</th><th>端口</th><th>位置</th><th>匿名</th><th>类型</th></tr>'
                '<tr><td>中国</td><td>1.2.3.4</td><td>1080</td><td>北京</td><td>高匿</td><td>SOCKS5</td></tr>'
                '<tr><td>中国</td><td>5.6.7.8</td><td>1081</td><td>北京</td><td>高匿</td><td>sk4</td></tr>'
                '<tr><td>中国</td><td>8.8.8.8</td><td>1082</td><td>北京</td><td>高匿</td><td>socks4a</td></tr>'
                '<tr><td>中国</td><td>7.7.7.7</td><td>1083</td><td>北京</td><td>高匿</td><td>socks5h</td></tr>'
                '<tr><td>中国</td><td>9.9.9.9</td><td>8080</td><td>北京</td><td>高匿</td><td>HTTP, SOCKS4, SOCKS5</td></tr>'
                '</table>')
        mock_wr.return_value.get.return_value = _make_response(
            text="", tree=etree.HTML(html))
        result = list(XicidailiFetcher().fetch())
        assert "socks5://1.2.3.4:1080" in result
        assert "socks4://5.6.7.8:1081" in result
        assert "socks4://8.8.8.8:1082" in result
        assert "socks5://7.7.7.7:1083" in result
        assert "9.9.9.9:8080" in result
        assert "socks5://9.9.9.9:8080" in result
        assert "socks4://9.9.9.9:8080" in result
        assert result.index("9.9.9.9:8080") < result.index("socks5://9.9.9.9:8080")
        assert result.index("socks5://9.9.9.9:8080") < result.index("socks4://9.9.9.9:8080")
        _assert_valid_proxies(result)
        assert mock_wr.return_value.get.call_count == 2
        assert mock_sleep.call_count == 1

    @patch("fetcher.sources.xicidaili.sleep", return_value=None)
    @patch("fetcher.sources.xicidaili.WebRequest")
    def test_type_column_http_only_returns_bare(self, mock_wr, mock_sleep):
        from fetcher.sources.xicidaili import XicidailiFetcher
        html = ('<table id="ip_list">'
                '<tr><th>IP</th><th>端口</th><th>类型</th></tr>'
                '<tr><td>1.2.3.4</td><td>8080</td><td>HTTP</td></tr>'
                '<tr><td>5.6.7.8</td><td>3128</td><td>HTTPS</td></tr>'
                '</table>')
        mock_wr.return_value.get.return_value = _make_response(
            text="", tree=etree.HTML(html))
        result = list(XicidailiFetcher().fetch())
        assert "1.2.3.4:8080" in result
        assert "5.6.7.8:3128" in result
        assert not any("socks" in p for p in result)

    @patch("fetcher.sources.xicidaili.sleep", return_value=None)
    @patch("fetcher.sources.xicidaili.WebRequest")
    def test_text_table_without_tree_parses_type(self, mock_wr, mock_sleep):
        from fetcher.sources.xicidaili import XicidailiFetcher
        html = ('<table id="ip_list"><tr><th>IP</th><th>端口</th><th>类型</th></tr>'
                '<tr><td>1.2.3.4</td><td>1080</td><td>socks5</td></tr>'
                '<tr><td>5.6.7.8</td><td>1081</td><td>sk4</td></tr></table>')
        mock_wr.return_value.get.return_value = _make_response(text=html, tree=None)
        result = list(XicidailiFetcher().fetch())
        assert "socks5://1.2.3.4:1080" in result
        assert "socks4://5.6.7.8:1081" in result

    @patch("fetcher.sources.xicidaili.sleep", return_value=None)
    @patch("fetcher.sources.xicidaili.WebRequest")
    def test_text_fallback(self, mock_wr, mock_sleep):
        from fetcher.sources.xicidaili import XicidailiFetcher
        mock_wr.return_value.get.return_value = _make_response(
            text="1.2.3.4:8080 5.6.7.8:3128", tree=None)
        result = list(XicidailiFetcher().fetch())
        assert "1.2.3.4:8080" in result
        assert "5.6.7.8:3128" in result

    @patch("fetcher.sources.xicidaili.sleep", return_value=None)
    @patch("fetcher.sources.xicidaili.WebRequest")
    def test_text_fallback_preserves_scheme(self, mock_wr, mock_sleep):
        from fetcher.sources.xicidaili import XicidailiFetcher
        mock_wr.return_value.get.return_value = _make_response(
            text="socks5://1.2.3.4:1080 socks4://5.6.7.8:1081 9.9.9.9:8080",
            tree=None)
        result = list(XicidailiFetcher().fetch())
        assert "socks5://1.2.3.4:1080" in result
        assert "socks4://5.6.7.8:1081" in result
        assert "9.9.9.9:8080" in result

    @patch("fetcher.sources.xicidaili.sleep", return_value=None)
    @patch("fetcher.sources.xicidaili.WebRequest")
    def test_only_nn_nt_requested(self, mock_wr, mock_sleep):
        from fetcher.sources.xicidaili import XicidailiFetcher
        mock_wr.return_value.get.return_value = _make_response(text="", tree=None)
        assert list(XicidailiFetcher().fetch()) == []
        called_urls = [call[0][0] for call in mock_wr.return_value.get.call_args_list]
        assert called_urls == ["https://www.xicidaili.com/nn/",
                               "https://www.xicidaili.com/nt/"]
        assert mock_sleep.call_count == 1

    @patch("fetcher.sources.xicidaili.sleep", return_value=None)
    @patch("fetcher.sources.xicidaili.WebRequest")
    def test_second_page_failure_keeps_first(self, mock_wr, mock_sleep):
        from fetcher.sources.xicidaili import XicidailiFetcher
        ok = _make_response(
            text="", tree=etree.HTML(
                '<table id="ip_list"><tr><th>IP</th></tr>'
                '<tr><td>1.2.3.4</td><td>8080</td></tr></table>'))

        def side_effect(url, **kwargs):
            if url.endswith("/nt/"):
                raise RuntimeError("boom")
            return ok

        mock_wr.return_value.get.side_effect = side_effect
        result = list(XicidailiFetcher().fetch())
        assert "1.2.3.4:8080" in result
        assert mock_wr.return_value.get.call_count == 2

    @patch("fetcher.sources.xicidaili.sleep", return_value=None)
    @patch("fetcher.sources.xicidaili.WebRequest")
    def test_exception_does_not_raise(self, mock_wr, mock_sleep):
        from fetcher.sources.xicidaili import XicidailiFetcher
        mock_wr.return_value.get.side_effect = RuntimeError("boom")
        assert list(XicidailiFetcher().fetch()) == []


class TestData5uFetcher(object):

    @staticmethod
    def _port_code(port):
        key = 'ABCDEFGHIZ'
        return "".join(key[int(d)] for d in str(port * 8))

    @classmethod
    def _encoded_ul(cls, ip, port, proxy_type=None):
        """按 key='ABCDEFGHIZ' 生成 class 编码的 ul, 可选类型列"""
        extra = ""
        if proxy_type:
            extra = (
                '<span><li>高匿</li></span>'
                '<span><li><a href="/free/type/%s/">%s</a></li></span>'
                % (proxy_type.lower(), proxy_type))
        return ('<ul class="l2"><span><li>%s</li></span>'
                '<span><li class="port %s">0000</li></span>%s</ul>'
                % (ip, cls._port_code(port), extra))

    @patch("fetcher.sources.data5u.sleep", return_value=None)
    @patch("fetcher.sources.data5u.WebRequest")
    def test_fetch(self, mock_wr, mock_sleep):
        from fetcher.sources.data5u import Data5uFetcher
        http_html = (self._encoded_ul("1.2.3.4", 8080, "https")
                     + self._encoded_ul("5.6.7.8", 3128, "http"))
        socks5_html = self._encoded_ul("6.7.8.9", 1080, "socks5")
        socks4_html = self._encoded_ul("9.8.7.6", 1081, "socks4")

        def side_effect(url, **kwargs):
            if "/type/socks5/" in url:
                return _make_response(text="", tree=etree.HTML(socks5_html))
            if "/type/socks4/" in url:
                return _make_response(text="", tree=etree.HTML(socks4_html))
            return _make_response(text="", tree=etree.HTML(http_html))

        mock_wr.return_value.get.side_effect = side_effect
        result = list(Data5uFetcher().fetch())
        assert "1.2.3.4:8080" in result
        assert "5.6.7.8:3128" in result
        assert "socks5://6.7.8.9:1080" in result
        assert "socks4://9.8.7.6:1081" in result
        _assert_valid_proxies(result)
        called_urls = [call[0][0] for call in mock_wr.return_value.get.call_args_list]
        assert called_urls == [url for _, url in Data5uFetcher.urls]
        assert mock_wr.return_value.get.call_count == 4
        assert mock_sleep.call_count == 3
        for call in mock_sleep.call_args_list:
            assert call[0][0] == 2

    @patch("fetcher.sources.data5u.sleep", return_value=None)
    @patch("fetcher.sources.data5u.WebRequest")
    def test_socks_urls_include_real_pages(self, mock_wr, mock_sleep):
        from fetcher.sources.data5u import Data5uFetcher
        urls = [url for _, url in Data5uFetcher.urls]
        assert "http://www.data5u.com/free/type/socks5/index.html" in urls
        assert "http://www.data5u.com/free/type/socks4/index.html" in urls
        assert urls.index("http://www.data5u.com/free/gnpt/index.shtml") < \
            urls.index("http://www.data5u.com/free/type/socks5/index.html") < \
            urls.index("http://www.data5u.com/free/type/socks4/index.html")

    @patch("fetcher.sources.data5u.sleep", return_value=None)
    @patch("fetcher.sources.data5u.WebRequest")
    def test_dedup_across_pages(self, mock_wr, mock_sleep):
        from fetcher.sources.data5u import Data5uFetcher
        html = self._encoded_ul("1.2.3.4", 8080)
        mock_wr.return_value.get.return_value = _make_response(
            text="", tree=etree.HTML(html))
        result = list(Data5uFetcher().fetch())
        # 无类型列: HTTP 页输出裸 ip:port, socks5/socks4 页按页类型输出
        assert result.count("1.2.3.4:8080") == 1
        assert result.count("socks5://1.2.3.4:8080") == 1
        assert result.count("socks4://1.2.3.4:8080") == 1
        assert mock_sleep.call_count == 3

    @patch("fetcher.sources.data5u.sleep", return_value=None)
    @patch("fetcher.sources.data5u.WebRequest")
    def test_socks_type_aliases_and_default(self, mock_wr, mock_sleep):
        from fetcher.sources.data5u import Data5uFetcher
        # HTTP 页面: 混入类型为 socks5/sk4 的行时按类型列输出
        http_html = (
            self._encoded_ul("1.1.1.1", 8080, "http")
            + self._encoded_ul("2.2.2.2", 8081, "SOCKS5")
            + self._encoded_ul("3.3.3.3", 8082, "sk4")
            + self._encoded_ul("9.9.9.9", 8088, "HTTP, SOCKS4, SOCKS5"))
        # socks5 页面: 类型缺失按 socks5, 别名 sk5/socks5h 归 socks5, socks4a 归 socks4
        socks5_html = (
            self._encoded_ul("4.4.4.4", 1080)
            + self._encoded_ul("5.5.5.5", 1081, "sk5")
            + self._encoded_ul("6.6.6.6", 1082, "socks5h")
            + self._encoded_ul("7.7.7.7", 1083, "socks4a"))
        # socks4 页面: 类型缺失按 socks4, socks5 类型列覆盖为 socks5
        socks4_html = (
            self._encoded_ul("8.8.8.8", 1084)
            + self._encoded_ul("8.8.4.4", 1085, "socks5"))

        def side_effect(url, **kwargs):
            if "/type/socks5/" in url:
                return _make_response(text="", tree=etree.HTML(socks5_html))
            if "/type/socks4/" in url:
                return _make_response(text="", tree=etree.HTML(socks4_html))
            return _make_response(text="", tree=etree.HTML(http_html))

        mock_wr.return_value.get.side_effect = side_effect
        result = list(Data5uFetcher().fetch())
        assert "1.1.1.1:8080" in result
        assert "socks5://2.2.2.2:8081" in result
        assert "socks4://3.3.3.3:8082" in result
        assert "9.9.9.9:8088" in result
        assert "socks5://9.9.9.9:8088" in result
        assert "socks4://9.9.9.9:8088" in result
        assert "socks5://4.4.4.4:1080" in result
        assert "socks5://5.5.5.5:1081" in result
        assert "socks5://6.6.6.6:1082" in result
        assert "socks4://7.7.7.7:1083" in result
        assert "socks4://8.8.8.8:1084" in result
        assert "socks5://8.8.4.4:1085" in result
        assert result.index("9.9.9.9:8088") < result.index("socks5://9.9.9.9:8088")
        assert result.index("socks5://9.9.9.9:8088") < result.index("socks4://9.9.9.9:8088")
        _assert_valid_proxies(result)

    @patch("fetcher.sources.data5u.sleep", return_value=None)
    @patch("fetcher.sources.data5u.WebRequest")
    def test_socks_request_failure_keeps_http(self, mock_wr, mock_sleep):
        from fetcher.sources.data5u import Data5uFetcher
        http_html = self._encoded_ul("1.2.3.4", 8080, "http")

        def side_effect(url, **kwargs):
            if "/type/socks" in url:
                raise RuntimeError("socks boom")
            return _make_response(text="", tree=etree.HTML(http_html))

        mock_wr.return_value.get.side_effect = side_effect
        result = list(Data5uFetcher().fetch())
        assert result == ["1.2.3.4:8080"]
        assert mock_wr.return_value.get.call_count == 4
        assert mock_sleep.call_count == 3

    @patch("fetcher.sources.data5u.sleep", return_value=None)
    @patch("fetcher.sources.data5u.WebRequest")
    def test_http_text_fallback_preserves_scheme(self, mock_wr, mock_sleep):
        from fetcher.sources.data5u import Data5uFetcher
        mock_wr.return_value.get.return_value = _make_response(
            text="socks5://1.2.3.4:1080 socks4://5.6.7.8:1081", tree=None)
        result = list(Data5uFetcher().fetch())
        # 四个页面都返回同样文本: HTTP 页保留显式 scheme, socks 页也输出对应 scheme
        assert "socks5://1.2.3.4:1080" in result
        assert "socks4://5.6.7.8:1081" in result

    @patch("fetcher.sources.data5u.sleep", return_value=None)
    @patch("fetcher.sources.data5u.WebRequest")
    def test_bad_class_ignored(self, mock_wr, mock_sleep):
        from fetcher.sources.data5u import Data5uFetcher
        html = ('<ul class="l2"><span><li>1.2.3.4</li></span>'
                '<span><li class="port !!!">0000</li></span></ul>')
        mock_wr.return_value.get.return_value = _make_response(
            text="", tree=etree.HTML(html))
        assert list(Data5uFetcher().fetch()) == []

    @patch("fetcher.sources.data5u.sleep", return_value=None)
    @patch("fetcher.sources.data5u.WebRequest")
    def test_exception_does_not_raise(self, mock_wr, mock_sleep):
        from fetcher.sources.data5u import Data5uFetcher
        mock_wr.return_value.get.side_effect = RuntimeError("boom")
        assert list(Data5uFetcher().fetch()) == []


class TestGoubanjiaFetcher(object):

    @patch("fetcher.sources.goubanjia.WebRequest")
    def test_fetch_obfuscated_ip(self, mock_wr):
        from fetcher.sources.goubanjia import GoubanjiaFetcher
        html = ('<table><tr><td class="ip">'
                '<span>1.</span><span>2.</span><span>3.</span><span>4</span>'
                '<span style="display:none">9</span><span>:</span>'
                '<span class="port CFACE">9054</span>'
                '</td></tr></table>')

        def side_effect(url, **kwargs):
            if "/free/type/" in url:
                return _make_response(text="", tree=None)
            return _make_response(text="", tree=etree.HTML(html))

        mock_wr.return_value.get.side_effect = side_effect
        result = list(GoubanjiaFetcher().fetch())
        assert result == ["1.2.3.4:3128"]
        _assert_valid_proxies(result)
        assert mock_wr.return_value.get.call_count == 3

    @patch("fetcher.sources.goubanjia.WebRequest")
    def test_text_fallback(self, mock_wr):
        from fetcher.sources.goubanjia import GoubanjiaFetcher

        def side_effect(url, **kwargs):
            if "/free/type/" in url:
                return _make_response(text="", tree=None)
            return _make_response(text="<p>5.6.7.8:8080</p>", tree=None)

        mock_wr.return_value.get.side_effect = side_effect
        result = list(GoubanjiaFetcher().fetch())
        assert "5.6.7.8:8080" in result

    @patch("fetcher.sources.goubanjia.WebRequest")
    def test_socks_pages_and_type_column(self, mock_wr):
        from fetcher.sources.goubanjia import GoubanjiaFetcher
        socks5_html = _goubanjia_table(
            _goubanjia_row("1.2.3.4", 3128, "<td>高匿</td><td>socks5</td>"),
            _goubanjia_row("2.3.4.5", 1080, "<td>高匿</td><td>sk4</td>"),
            _goubanjia_row("9.9.9.9", 8080,
                           "<td>高匿</td><td>HTTP, SOCKS4, SOCKS5</td>"))
        socks4_html = _goubanjia_table(
            _goubanjia_row("6.7.8.9", 1080, "<td>高匿</td><td>socks4a</td>"),
            _goubanjia_row("7.8.9.10", 1081, "<td>高匿</td>"),
            _goubanjia_row("8.9.10.11", 1082, "<td>高匿</td><td>socks5h</td>"))

        def side_effect(url, **kwargs):
            if "/type/socks5/" in url:
                return _make_response(text="", tree=etree.HTML(socks5_html))
            if "/type/socks4/" in url:
                return _make_response(text="", tree=etree.HTML(socks4_html))
            return _make_response(text="", tree=etree.HTML("<table></table>"))

        mock_wr.return_value.get.side_effect = side_effect
        result = list(GoubanjiaFetcher().fetch())
        assert "socks5://1.2.3.4:3128" in result
        assert "socks4://2.3.4.5:1080" in result
        assert "9.9.9.9:8080" in result
        assert "socks5://9.9.9.9:8080" in result
        assert "socks4://9.9.9.9:8080" in result
        assert "socks4://6.7.8.9:1080" in result
        assert "socks4://7.8.9.10:1081" in result  # 类型缺失按页面默认 socks4
        assert "socks5://8.9.10.11:1082" in result  # 类型列覆盖页面默认
        assert result.index("9.9.9.9:8080") < result.index("socks5://9.9.9.9:8080")
        assert result.index("socks5://9.9.9.9:8080") < result.index("socks4://9.9.9.9:8080")
        _assert_valid_proxies(result)

    @patch("fetcher.sources.goubanjia.WebRequest")
    def test_urls_order_and_no_sleep(self, mock_wr):
        from fetcher.sources.goubanjia import GoubanjiaFetcher
        mock_wr.return_value.get.return_value = _make_response(text="", tree=None)
        assert list(GoubanjiaFetcher().fetch()) == []
        called_urls = [call[0][0] for call in mock_wr.return_value.get.call_args_list]
        assert called_urls == [
            "http://www.goubanjia.com/",
            "http://www.goubanjia.com/free/type/socks5/index.shtml",
            "http://www.goubanjia.com/free/type/socks4/index.shtml",
        ]

    @patch("fetcher.sources.goubanjia.WebRequest")
    def test_socks_request_failure_keeps_http(self, mock_wr):
        from fetcher.sources.goubanjia import GoubanjiaFetcher
        html = _goubanjia_table(_goubanjia_row("1.2.3.4", 3128))

        def side_effect(url, **kwargs):
            if "/free/type/" in url:
                raise RuntimeError("socks boom")
            return _make_response(text="", tree=etree.HTML(html))

        mock_wr.return_value.get.side_effect = side_effect
        result = list(GoubanjiaFetcher().fetch())
        assert result == ["1.2.3.4:3128"]
        assert mock_wr.return_value.get.call_count == 3

    @patch("fetcher.sources.goubanjia.WebRequest")
    def test_text_fallback_preserves_scheme(self, mock_wr):
        from fetcher.sources.goubanjia import GoubanjiaFetcher

        def side_effect(url, **kwargs):
            if "/free/type/" in url:
                return _make_response(text="", tree=None)
            return _make_response(
                text="<p>socks5://1.2.3.4:1080 socks4://5.6.7.8:1081</p>",
                tree=None)

        mock_wr.return_value.get.side_effect = side_effect
        result = list(GoubanjiaFetcher().fetch())
        assert "socks5://1.2.3.4:1080" in result
        assert "socks4://5.6.7.8:1081" in result

    @patch("fetcher.sources.goubanjia.WebRequest")
    def test_empty_response_returns_empty(self, mock_wr):
        from fetcher.sources.goubanjia import GoubanjiaFetcher
        mock_wr.return_value.get.return_value = _make_response(text="", tree=None)
        assert list(GoubanjiaFetcher().fetch()) == []

    @patch("fetcher.sources.goubanjia.WebRequest")
    def test_exception_does_not_raise(self, mock_wr):
        from fetcher.sources.goubanjia import GoubanjiaFetcher
        mock_wr.return_value.get.side_effect = RuntimeError("boom")
        assert list(GoubanjiaFetcher().fetch()) == []


class TestSpysOneFetcher(object):

    @patch("fetcher.sources.spysone.sleep", return_value=None)
    @patch("fetcher.sources.spysone.WebRequest")
    def test_fetch(self, mock_wr, mock_sleep):
        from fetcher.sources.spysone import SpysOneFetcher
        html = ('<tr><td>1.2.3.4</td><td>CN</td><td>8080</td></tr>'
                '<tr><td>5.6.7.8</td><td>US</td><td>3128</td></tr>')

        def side_effect(url, **kwargs):
            if "socks-proxy-list" in url:
                return _make_response(text="")
            return _make_response(text=html)

        mock_wr.return_value.get.side_effect = side_effect
        result = list(SpysOneFetcher().fetch())
        assert "1.2.3.4:8080" in result
        assert "5.6.7.8:3128" in result
        _assert_valid_proxies(result)
        called_urls = [call[0][0] for call in mock_wr.return_value.get.call_args_list]
        assert called_urls == [
            "http://spys.one/en/http-proxy-list/",
            "http://spys.one/en/https-ssl-proxy",
            "http://spys.one/en/socks-proxy-list/",
        ]
        assert mock_wr.return_value.get.call_count == 3
        assert mock_sleep.call_count == 2
        for call in mock_sleep.call_args_list:
            assert call[0][0] == 2

    @patch("fetcher.sources.spysone.sleep", return_value=None)
    @patch("fetcher.sources.spysone.WebRequest")
    def test_socks_page_type_column(self, mock_wr, mock_sleep):
        from fetcher.sources.spysone import SpysOneFetcher
        html = (
            '<table>'
            '<tr><td>1.2.3.4</td><td>SOCKS5</td><td>CN</td><td>1080</td></tr>'
            '<tr><td>1.2.3.5</td><td>sk4</td><td>CN</td><td>1081</td></tr>'
            '<tr><td>1.2.3.6</td><td>socks4a</td><td>CN</td><td>1082</td></tr>'
            '<tr><td>1.2.3.7</td><td>socks5h</td><td>CN</td><td>1083</td></tr>'
            '<tr><td>1.2.3.8</td><td>HTTP, SOCKS4, SOCKS5</td><td>CN</td><td>8080</td></tr>'
            '<tr><td>1.2.3.9:1085</td><td>SOCKS5</td><td>CN</td><td></td></tr>'
            '<tr><td>2.3.4.5</td><td>CN</td><td>1086</td></tr>'
            '</table>')

        def side_effect(url, **kwargs):
            if "socks-proxy-list" in url:
                return _make_response(text=html)
            return _make_response(text="")

        mock_wr.return_value.get.side_effect = side_effect
        result = list(SpysOneFetcher().fetch())
        assert "socks5://1.2.3.4:1080" in result
        assert "socks4://1.2.3.5:1081" in result
        assert "socks4://1.2.3.6:1082" in result
        assert "socks5://1.2.3.7:1083" in result
        assert "1.2.3.9:1085" not in result
        assert "socks5://1.2.3.9:1085" in result
        assert "socks5://2.3.4.5:1086" in result  # 类型缺失按 socks 页默认 socks5
        assert "1.2.3.8:8080" in result
        assert "socks5://1.2.3.8:8080" in result
        assert "socks4://1.2.3.8:8080" in result
        assert result.index("1.2.3.8:8080") < result.index("socks5://1.2.3.8:8080")
        assert result.index("socks5://1.2.3.8:8080") < result.index("socks4://1.2.3.8:8080")
        _assert_valid_proxies(result)

    @patch("fetcher.sources.spysone.sleep", return_value=None)
    @patch("fetcher.sources.spysone.WebRequest")
    def test_socks_request_failure_keeps_http(self, mock_wr, mock_sleep):
        from fetcher.sources.spysone import SpysOneFetcher
        html = '<tr><td>1.2.3.4</td><td>CN</td><td>8080</td></tr>'

        def side_effect(url, **kwargs):
            if "socks-proxy-list" in url:
                raise RuntimeError("socks boom")
            return _make_response(text=html)

        mock_wr.return_value.get.side_effect = side_effect
        result = list(SpysOneFetcher().fetch())
        assert "1.2.3.4:8080" in result
        assert mock_wr.return_value.get.call_count == 3

    @patch("fetcher.sources.spysone.sleep", return_value=None)
    @patch("fetcher.sources.spysone.WebRequest")
    def test_text_fallback_preserves_scheme(self, mock_wr, mock_sleep):
        from fetcher.sources.spysone import SpysOneFetcher

        def side_effect(url, **kwargs):
            if "socks-proxy-list" in url:
                return _make_response(text="")
            return _make_response(text="socks5://1.2.3.4:1080")

        mock_wr.return_value.get.side_effect = side_effect
        result = list(SpysOneFetcher().fetch())
        # 行内显式 scheme 优先于页面默认类型
        assert "socks5://1.2.3.4:1080" in result

    @patch("fetcher.sources.spysone.sleep", return_value=None)
    @patch("fetcher.sources.spysone.WebRequest")
    def test_empty_response_returns_empty(self, mock_wr, mock_sleep):
        from fetcher.sources.spysone import SpysOneFetcher
        mock_wr.return_value.get.return_value = _make_response(text="")
        assert list(SpysOneFetcher().fetch()) == []

    @patch("fetcher.sources.spysone.sleep", return_value=None)
    @patch("fetcher.sources.spysone.WebRequest")
    def test_exception_does_not_raise(self, mock_wr, mock_sleep):
        from fetcher.sources.spysone import SpysOneFetcher
        mock_wr.return_value.get.side_effect = RuntimeError("boom")
        assert list(SpysOneFetcher().fetch()) == []


class TestWebanetlabsFetcher(object):

    @patch("fetcher.sources.webanetlabs.WebRequest")
    def test_fetch_plain_text(self, mock_wr):
        from fetcher.sources.webanetlabs import WebanetlabsFetcher
        text = ("<p>1.2.3.4:8080<br />5.6.7.8:3128<br />"
                "1.2.3.4:8080</p>")

        def side_effect(url, **kwargs):
            if "/publ/30" in url:
                return _make_response(text="")
            return _make_response(text=text)

        mock_wr.return_value.get.side_effect = side_effect
        result = list(WebanetlabsFetcher().fetch())
        assert "1.2.3.4:8080" in result
        assert "5.6.7.8:3128" in result
        assert result.count("1.2.3.4:8080") == 1
        _assert_valid_proxies(result)
        assert mock_wr.return_value.get.call_count == 2

    @patch("fetcher.sources.webanetlabs.WebRequest")
    def test_table_fallback(self, mock_wr):
        from fetcher.sources.webanetlabs import WebanetlabsFetcher
        text = '<table><tr><td>1.2.3.4</td><td>8080</td></tr></table>'

        def side_effect(url, **kwargs):
            if "/publ/30" in url:
                return _make_response(text="")
            return _make_response(text=text)

        mock_wr.return_value.get.side_effect = side_effect
        result = list(WebanetlabsFetcher().fetch())
        assert "1.2.3.4:8080" in result

    @patch("fetcher.sources.webanetlabs.WebRequest")
    def test_http_socks_urls_requested(self, mock_wr):
        from fetcher.sources.webanetlabs import WebanetlabsFetcher
        mock_wr.return_value.get.return_value = _make_response(text="")
        assert list(WebanetlabsFetcher().fetch()) == []
        called_urls = [call[0][0] for call in mock_wr.return_value.get.call_args_list]
        assert called_urls == [
            "http://webanetlabs.net/publ/24",
            "http://webanetlabs.net/publ/30",
        ]

    @patch("fetcher.sources.webanetlabs.WebRequest")
    def test_socks_page_sections_and_combined_protocol(self, mock_wr):
        from fetcher.sources.webanetlabs import WebanetlabsFetcher
        socks_text = (
            '<div class="eTitle"><a href="/publ/30-1">HTTP list</a></div>'
            '<p><strong>Рабочие high anonymous прокси сервера</strong></p>'
            '<p>1.1.1.1:8080<br />2.2.2.2:3128</p>'
            '<p style="text-align: center;"><strong>Socks 4 и Socks 5</strong></p>'
            '<p>5.6.7.8:<span style="color:#ff0000;">1080</span><br />'
            '9.9.9.9:1081</p>'
            '<div class="eTitle"><a href="/publ/30-2">next post</a></div>'
            '<p><strong>Рабочие high anonymous прокси сервера</strong></p>'
            '<p>3.3.3.3:8080</p>'
            '<p><strong>Socks 4 и Socks 5</strong></p>'
            '<p>4.4.4.4:<span>1082</span></p>'
            '<p><strong>Some other</strong></p>'
            '<p>7.7.7.7:9999</p>')

        def side_effect(url, **kwargs):
            if "/publ/30" in url:
                return _make_response(text=socks_text)
            return _make_response(text="")

        mock_wr.return_value.get.side_effect = side_effect
        result = list(WebanetlabsFetcher().fetch())
        for proxy in ("5.6.7.8:1080", "9.9.9.9:1081", "4.4.4.4:1082"):
            assert "socks5://%s" % proxy in result
            assert "socks4://%s" % proxy in result
            assert result.index("socks5://%s" % proxy) < \
                result.index("socks4://%s" % proxy)
        # HTTP 段落和后续非 socks 段落不应被误当 socks 输出
        for proxy in ("1.1.1.1:8080", "2.2.2.2:3128", "3.3.3.3:8080",
                      "7.7.7.7:9999"):
            assert proxy not in result
            assert "socks5://%s" % proxy not in result
            assert "socks4://%s" % proxy not in result
        _assert_valid_proxies(result)

    @patch("fetcher.sources.webanetlabs.WebRequest")
    def test_socks_section_single_protocol_headings(self, mock_wr):
        from fetcher.sources.webanetlabs import WebanetlabsFetcher
        socks_text = (
            '<p><strong>Socks 5</strong></p><p>1.2.3.4:1080</p>'
            '<p><strong>Socks 4</strong></p><p>5.6.7.8:1081</p>')

        def side_effect(url, **kwargs):
            if "/publ/30" in url:
                return _make_response(text=socks_text)
            return _make_response(text="")

        mock_wr.return_value.get.side_effect = side_effect
        result = list(WebanetlabsFetcher().fetch())
        assert "socks5://1.2.3.4:1080" in result
        assert "socks4://1.2.3.4:1080" not in result
        assert "socks4://5.6.7.8:1081" in result
        assert "socks5://5.6.7.8:1081" not in result
        _assert_valid_proxies(result)

    @patch("fetcher.sources.webanetlabs.WebRequest")
    def test_socks_page_text_fallback(self, mock_wr):
        from fetcher.sources.webanetlabs import WebanetlabsFetcher

        def side_effect(url, **kwargs):
            if "/publ/30" in url:
                return _make_response(text="1.2.3.4:1080")
            return _make_response(text="")

        mock_wr.return_value.get.side_effect = side_effect
        result = list(WebanetlabsFetcher().fetch())
        # 简化响应无标题时按 socks5 默认处理
        assert result == ["socks5://1.2.3.4:1080"]

    @patch("fetcher.sources.webanetlabs.WebRequest")
    def test_http_page_preserves_explicit_scheme(self, mock_wr):
        from fetcher.sources.webanetlabs import WebanetlabsFetcher

        def side_effect(url, **kwargs):
            if "/publ/30" in url:
                return _make_response(text="")
            return _make_response(text="<p>socks5://1.2.3.4:1080</p>")

        mock_wr.return_value.get.side_effect = side_effect
        result = list(WebanetlabsFetcher().fetch())
        assert result == ["socks5://1.2.3.4:1080"]

    @patch("fetcher.sources.webanetlabs.WebRequest")
    def test_socks_request_failure_keeps_http(self, mock_wr):
        from fetcher.sources.webanetlabs import WebanetlabsFetcher

        def side_effect(url, **kwargs):
            if "/publ/30" in url:
                raise RuntimeError("socks boom")
            return _make_response(text="<p>1.2.3.4:8080</p>")

        mock_wr.return_value.get.side_effect = side_effect
        result = list(WebanetlabsFetcher().fetch())
        assert result == ["1.2.3.4:8080"]
        assert mock_wr.return_value.get.call_count == 2

    @patch("fetcher.sources.webanetlabs.WebRequest")
    def test_empty_response_returns_empty(self, mock_wr):
        from fetcher.sources.webanetlabs import WebanetlabsFetcher
        mock_wr.return_value.get.return_value = _make_response(text="")
        assert list(WebanetlabsFetcher().fetch()) == []

    @patch("fetcher.sources.webanetlabs.WebRequest")
    def test_exception_does_not_raise(self, mock_wr):
        from fetcher.sources.webanetlabs import WebanetlabsFetcher
        mock_wr.return_value.get.side_effect = RuntimeError("boom")
        assert list(WebanetlabsFetcher().fetch()) == []


class TestAliveProxyFetcher(object):

    @staticmethod
    def _total_tasks():
        from fetcher.sources.aliveproxy import AliveProxyFetcher
        return len(AliveProxyFetcher.urls) + len(AliveProxyFetcher.socks_urls)

    @patch("fetcher.sources.aliveproxy.sleep", return_value=None)
    @patch("fetcher.sources.aliveproxy.WebRequest")
    def test_fetch_and_dedup(self, mock_wr, mock_sleep):
        from fetcher.sources.aliveproxy import AliveProxyFetcher
        http_html = _html_table([("1.2.3.4", "8080"), ("5.6.7.8", "3128")])
        socks5_html = (
            '<table><tr><td>9.9.9.9:1080<br>host.example</td>'
            '<td>US</td></tr></table>')
        socks4_html = (
            '<table><tr><td>8.8.8.8:1081<br>host.example</td>'
            '<td>DE</td></tr></table>')

        def side_effect(url, **kwargs):
            if "socks5-list" in url:
                return _make_response(text=socks5_html)
            if "socks4-list" in url:
                return _make_response(text=socks4_html)
            return _make_response(text=http_html)

        mock_wr.return_value.get.side_effect = side_effect
        result = list(AliveProxyFetcher().fetch())
        assert "1.2.3.4:8080" in result
        assert "5.6.7.8:3128" in result
        assert "socks5://9.9.9.9:1080" in result
        assert "socks4://8.8.8.8:1081" in result
        assert result.count("1.2.3.4:8080") == 1
        _assert_valid_proxies(result)
        # 逐个请求全部 HTTP + socks URL, 页面之间 sleep
        total = self._total_tasks()
        assert mock_wr.return_value.get.call_count == total
        assert mock_sleep.call_count == total - 1
        for call in mock_sleep.call_args_list:
            assert call[0][0] == 2

    @patch("fetcher.sources.aliveproxy.sleep", return_value=None)
    @patch("fetcher.sources.aliveproxy.WebRequest")
    def test_socks_urls_and_order(self, mock_wr, mock_sleep):
        from fetcher.sources.aliveproxy import AliveProxyFetcher
        mock_wr.return_value.get.return_value = _make_response(text="")
        assert list(AliveProxyFetcher().fetch()) == []
        called_urls = [call[0][0] for call in mock_wr.return_value.get.call_args_list]
        expected = list(AliveProxyFetcher.urls) + [
            url for _, url in AliveProxyFetcher.socks_urls]
        assert called_urls == expected
        assert "http://www.aliveproxy.com/socks5-list/" in called_urls
        assert "http://www.aliveproxy.com/socks4-list/" in called_urls

    @patch("fetcher.sources.aliveproxy.sleep", return_value=None)
    @patch("fetcher.sources.aliveproxy.WebRequest")
    def test_socks_pages_text_parsing(self, mock_wr, mock_sleep):
        from fetcher.sources.aliveproxy import AliveProxyFetcher

        def side_effect(url, **kwargs):
            if "socks5-list" in url:
                return _make_response(
                    text='<table><tr><td>1.2.3.4:1080<br>host</td></tr></table>')
            if "socks4-list" in url:
                return _make_response(
                    text='<table><tr><td>5.6.7.8:1081<br>host</td></tr></table>')
            return _make_response(text="")

        mock_wr.return_value.get.side_effect = side_effect
        result = list(AliveProxyFetcher().fetch())
        assert result == ["socks5://1.2.3.4:1080", "socks4://5.6.7.8:1081"]
        _assert_valid_proxies(result)

    @patch("fetcher.sources.aliveproxy.sleep", return_value=None)
    @patch("fetcher.sources.aliveproxy.WebRequest")
    def test_text_scheme_preserved(self, mock_wr, mock_sleep):
        from fetcher.sources.aliveproxy import AliveProxyFetcher

        def side_effect(url, **kwargs):
            if "socks5-list" in url:
                return _make_response(
                    text="<p>socks4://1.2.3.4:1080</p>")
            return _make_response(text="")

        mock_wr.return_value.get.side_effect = side_effect
        result = list(AliveProxyFetcher().fetch())
        assert result == ["socks4://1.2.3.4:1080"]

    @patch("fetcher.sources.aliveproxy.sleep", return_value=None)
    @patch("fetcher.sources.aliveproxy.WebRequest")
    def test_socks_failure_keeps_http(self, mock_wr, mock_sleep):
        from fetcher.sources.aliveproxy import AliveProxyFetcher
        http_html = _html_table([("1.2.3.4", "8080")])

        def side_effect(url, **kwargs):
            if "socks" in url:
                raise RuntimeError("socks boom")
            return _make_response(text=http_html)

        mock_wr.return_value.get.side_effect = side_effect
        result = list(AliveProxyFetcher().fetch())
        assert "1.2.3.4:8080" in result
        assert not any("socks" in p for p in result)
        assert mock_wr.return_value.get.call_count == self._total_tasks()

    @patch("fetcher.sources.aliveproxy.sleep", return_value=None)
    @patch("fetcher.sources.aliveproxy.WebRequest")
    def test_one_url_failure_does_not_abort_others(self, mock_wr, mock_sleep):
        from fetcher.sources.aliveproxy import AliveProxyFetcher
        ok = _make_response(text=_html_table([("5.6.7.8", "3128")]))

        def side_effect(url, **kwargs):
            if "high-anonymity" in url:
                raise RuntimeError("boom")
            if "socks" in url:
                return _make_response(text="")
            return ok

        mock_wr.return_value.get.side_effect = side_effect
        result = list(AliveProxyFetcher().fetch())
        assert "5.6.7.8:3128" in result
        assert mock_wr.return_value.get.call_count == self._total_tasks()

    @patch("fetcher.sources.aliveproxy.sleep", return_value=None)
    @patch("fetcher.sources.aliveproxy.WebRequest")
    def test_empty_response_returns_empty(self, mock_wr, mock_sleep):
        from fetcher.sources.aliveproxy import AliveProxyFetcher
        mock_wr.return_value.get.return_value = _make_response(text="")
        assert list(AliveProxyFetcher().fetch()) == []
