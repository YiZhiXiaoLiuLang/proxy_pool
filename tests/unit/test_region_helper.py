# -*- coding: utf-8 -*-
"""
-------------------------------------------------
   File Name：     test_region_helper.py
   Description :   ip2region 本地地区解析测试
   Author :        JHao
   date：          2026/12/05
-------------------------------------------------
   Change Activity:
                   2026/12/05: 新增本地地区解析测试
-------------------------------------------------
"""
__author__ = 'JHao'

from unittest.mock import MagicMock, patch

import helper.regionHelper as region_helper


def _reset(monkeypatch, searcher=None, loaded=True):
    monkeypatch.setattr(region_helper, "_searcher", searcher)
    monkeypatch.setattr(region_helper, "_loaded", loaded)


class TestToCountryCode:

    def test_chinese_country(self):
        assert region_helper._to_country_code("中国") == "CN"
        assert region_helper._to_country_code("美国") == "US"
        assert region_helper._to_country_code("香港") == "HK"

    def test_iso_code(self):
        assert region_helper._to_country_code("us") == "US"
        assert region_helper._to_country_code("CN") == "CN"

    def test_empty_and_zero(self):
        assert region_helper._to_country_code("") == ""
        assert region_helper._to_country_code("0") == ""


class TestGetRegion:

    def test_local_lookup_cn(self, monkeypatch):
        fake = MagicMock()
        fake.search.return_value = "中国|江苏省|南京市|0|CN"
        _reset(monkeypatch, fake)
        assert region_helper.getRegion("1.2.3.4") == "CN"
        fake.search.assert_called_once_with("1.2.3.4")

    def test_local_lookup_foreign(self, monkeypatch):
        fake = MagicMock()
        fake.search.return_value = "United States|California|0|Google|US"
        _reset(monkeypatch, fake)
        assert region_helper.getRegion("8.8.8.8") == "US"

    def test_hk_is_distinct(self, monkeypatch):
        fake = MagicMock()
        fake.search.return_value = "中国|香港特别行政区|0|阿里|CN"
        _reset(monkeypatch, fake)
        # ip2region 把香港归在 "中国" 下, 这里仍返回 CN
        assert region_helper.getRegion("47.85.161.37") == "CN"

    def test_empty_local_result_falls_back(self, monkeypatch):
        fake = MagicMock()
        fake.search.return_value = ""
        _reset(monkeypatch, fake)
        with patch("util.webRequest.WebRequest") as mock_wr:
            mock_wr.return_value.get.return_value.json = {"country_code": "JP"}
            assert region_helper.getRegion("1.2.3.4") == "JP"

    def test_no_searcher_falls_back(self, monkeypatch):
        _reset(monkeypatch, None)
        with patch("util.webRequest.WebRequest") as mock_wr:
            mock_wr.return_value.get.return_value.json = {"country_code": "SG"}
            assert region_helper.getRegion("1.2.3.4") == "SG"

    def test_both_fail_returns_error(self, monkeypatch):
        _reset(monkeypatch, None)
        with patch("util.webRequest.WebRequest") as mock_wr:
            mock_wr.return_value.get.side_effect = RuntimeError("timeout")
            assert region_helper.getRegion("1.2.3.4") == "error"
