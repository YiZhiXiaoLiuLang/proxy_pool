# -*- coding: utf-8 -*-
"""
-------------------------------------------------
   File Name：     test_fetcher_sources_extra.py
   Description :   补充代理源测试
   Author :        JHao
   date：          2026/11/21
-------------------------------------------------
   Change Activity:
                   2026/11/21: 新增 ip66 代理源测试
                   2026/12/19: 补充 ip66 仅 HTTP 接口与 scheme 保留解析测试
-------------------------------------------------
"""
__author__ = 'JHao'

from unittest.mock import patch, MagicMock

from fetcher.baseFetcher import BaseFetcher


def _response(text=""):
    resp = MagicMock()
    resp.text = text
    return resp


class TestIp66Fetcher(object):

    @patch("fetcher.sources.ip66.WebRequest")
    def test_fetch(self, mock_wr):
        from fetcher.sources.ip66 import Ip66Fetcher
        mock_wr.return_value.get.return_value = _response(
            "1.2.3.4:8080\n5.6.7.8:3128\n1.2.3.4:8080")
        result = list(Ip66Fetcher().fetch())
        assert "1.2.3.4:8080" in result
        assert "5.6.7.8:3128" in result
        assert result.count("1.2.3.4:8080") == 1

    @patch("fetcher.sources.ip66.WebRequest")
    def test_empty_response(self, mock_wr):
        from fetcher.sources.ip66 import Ip66Fetcher
        mock_wr.return_value.get.return_value = _response("")
        assert list(Ip66Fetcher().fetch()) == []

    @patch("fetcher.sources.ip66.WebRequest")
    def test_exception_does_not_raise(self, mock_wr):
        from fetcher.sources.ip66 import Ip66Fetcher
        mock_wr.return_value.get.side_effect = RuntimeError("boom")
        assert list(Ip66Fetcher().fetch()) == []

    def test_interface(self):
        from fetcher.sources.ip66 import Ip66Fetcher
        assert Ip66Fetcher.name
        assert Ip66Fetcher.url
        assert isinstance(Ip66Fetcher.enabled, bool)
        assert issubclass(Ip66Fetcher, BaseFetcher)
        assert hasattr(Ip66Fetcher, "fetch")

    @patch("fetcher.sources.ip66.WebRequest")
    def test_only_http_endpoints(self, mock_wr):
        """66ip 无 socks 接口, 仅保留原有两条 HTTP 提取接口"""
        from fetcher.sources.ip66 import Ip66Fetcher
        mock_wr.return_value.get.return_value = _response("")
        list(Ip66Fetcher().fetch(count=5))
        calls = mock_wr.return_value.get.call_args_list
        urls = [c[0][0] for c in calls]
        assert len(urls) == 2
        assert urls[0].startswith("http://www.66ip.cn/mo.php")
        assert "tqsl=5" in urls[0]
        assert urls[1].startswith("http://www.66ip.cn/nmtq.php")
        assert "getnum=5" in urls[1]
        assert all("socks" not in u.lower() for u in urls)
        for call in calls:
            assert call[1].get("timeout") == 10
            assert call[1].get("retry_time") == 1

    @patch("fetcher.sources.ip66.WebRequest")
    def test_preserve_socks_scheme(self, mock_wr):
        """若响应行自带 socks 协议 scheme, 解析时规范化为 socks4:// / socks5://"""
        from fetcher.sources.ip66 import Ip66Fetcher
        mock_wr.return_value.get.return_value = _response(
            "socks5://1.2.3.4:1080\nsk4://5.6.7.8:1080\n"
            "socks4a://6.7.8.9:1080\nsocks5h://7.8.9.10:1080\n"
            "http://8.8.8.8:3128\n9.9.9.9:8080\n")
        result = list(Ip66Fetcher().fetch(count=5))
        assert result == [
            "socks5://1.2.3.4:1080",
            "socks4://5.6.7.8:1080",
            "socks4://6.7.8.9:1080",
            "socks5://7.8.9.10:1080",
            "8.8.8.8:3128",
            "9.9.9.9:8080",
        ]
