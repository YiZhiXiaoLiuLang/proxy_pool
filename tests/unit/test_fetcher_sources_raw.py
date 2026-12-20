# -*- coding: utf-8 -*-
"""
-------------------------------------------------
   File Name：     test_fetcher_sources_raw.py
   Description :   纯文本代理源 fetcher 测试(raw 组)
   Author :        JHao
   date：          2026/11/21
-------------------------------------------------
   Change Activity:
                   2026/11/21: 新增 raw 组代理源测试
                   2026/12/19: 补充 socks4/socks5 多列表采集规则与异常隔离测试
-------------------------------------------------
"""
__author__ = 'JHao'

import importlib
import re
from unittest.mock import MagicMock, patch

import pytest

from fetcher.baseFetcher import BaseFetcher


# (module_path, class_name, expected_name, expected_url)
FETCHER_CLASSES = [
    ("fetcher.sources.monosans", "MonosansFetcher", "monosans",
     "https://github.com/monosans/proxy-list"),
    ("fetcher.sources.thespeedx", "TheSpeedXFetcher", "thespeedx",
     "https://github.com/TheSpeedX/SOCKS-List"),
    ("fetcher.sources.roosterkid", "RoosterkidFetcher", "roosterkid",
     "https://github.com/roosterkid/openproxylist"),
    ("fetcher.sources.openproxylist_xyz", "OpenProxyListXyzFetcher", "openproxylist_xyz",
     "https://openproxylist.xyz"),
    ("fetcher.sources.proxyspace", "ProxySpaceFetcher", "proxyspace",
     "https://proxyspace.pro"),
    ("fetcher.sources.clarketm", "ClarketmFetcher", "clarketm",
     "https://github.com/clarketm/proxy-list"),
    ("fetcher.sources.mmpx12", "Mmpx12Fetcher", "mmpx12",
     "https://github.com/mmpx12/proxy-list"),
    ("fetcher.sources.fyvri", "FyvriFetcher", "fyvri",
     "https://github.com/fyvri/fresh-proxy-list"),
    ("fetcher.sources.proxiflyraw", "ProxiflyRawFetcher", "proxifly_raw",
     "https://proxifly.dev/"),
]

PARAMS = [pytest.param(module_path, class_name, name, url,
                       id=name.replace("_", "-"))
          for module_path, class_name, name, url in FETCHER_CLASSES]

# 各源实际请求顺序: (输出 scheme, URL)。
# scheme=None 为 HTTP 列表(输出裸 ip:port); socks4/socks5 输出带 scheme 候选。
PROXY_URLS = {
    "monosans": [
        (None, "https://raw.githubusercontent.com/monosans/proxy-list/"
               "main/proxies/http.txt"),
        ("socks5", "https://raw.githubusercontent.com/monosans/proxy-list/"
                   "main/proxies/socks5.txt"),
        ("socks4", "https://raw.githubusercontent.com/monosans/proxy-list/"
                   "main/proxies/socks4.txt"),
    ],
    "thespeedx": [
        (None, "https://raw.githubusercontent.com/TheSpeedX/SOCKS-List/master/http.txt"),
        ("socks5", "https://raw.githubusercontent.com/TheSpeedX/SOCKS-List/master/socks5.txt"),
        ("socks4", "https://raw.githubusercontent.com/TheSpeedX/SOCKS-List/master/socks4.txt"),
    ],
    "roosterkid": [
        (None, "https://raw.githubusercontent.com/roosterkid/openproxylist/"
               "main/HTTPS_RAW.txt"),
        ("socks5", "https://raw.githubusercontent.com/roosterkid/openproxylist/"
                   "main/SOCKS5_RAW.txt"),
        ("socks4", "https://raw.githubusercontent.com/roosterkid/openproxylist/"
                   "main/SOCKS4_RAW.txt"),
    ],
    "openproxylist_xyz": [
        (None, "https://openproxylist.xyz/http.txt"),
        ("socks5", "https://openproxylist.xyz/socks5.txt"),
        ("socks4", "https://openproxylist.xyz/socks4.txt"),
    ],
    "proxyspace": [
        (None, "https://proxyspace.pro/http.txt"),
        ("socks5", "https://proxyspace.pro/socks5.txt"),
        ("socks4", "https://proxyspace.pro/socks4.txt"),
    ],
    "clarketm": [
        (None, "https://raw.githubusercontent.com/clarketm/proxy-list/"
               "master/proxy-list-raw.txt"),
    ],
    "mmpx12": [
        (None, "https://raw.githubusercontent.com/mmpx12/proxy-list/master/http.txt"),
        ("socks5", "https://raw.githubusercontent.com/mmpx12/proxy-list/master/socks5.txt"),
        ("socks4", "https://raw.githubusercontent.com/mmpx12/proxy-list/master/socks4.txt"),
    ],
    "fyvri": [
        (None, "https://raw.githubusercontent.com/fyvri/fresh-proxy-list/"
               "archive/storage/classic/http.txt"),
        ("socks5", "https://raw.githubusercontent.com/fyvri/fresh-proxy-list/"
                   "archive/storage/classic/socks5.txt"),
        ("socks4", "https://raw.githubusercontent.com/fyvri/fresh-proxy-list/"
                   "archive/storage/classic/socks4.txt"),
    ],
    "proxifly_raw": [
        (None, "https://raw.githubusercontent.com/proxifly/free-proxy-list/"
               "main/proxies/protocols/http/data.txt"),
        ("socks5", "https://raw.githubusercontent.com/proxifly/free-proxy-list/"
                   "main/proxies/protocols/socks5/data.txt"),
        ("socks4", "https://raw.githubusercontent.com/proxifly/free-proxy-list/"
                   "main/proxies/protocols/socks4/data.txt"),
    ],
}

# proxifly 的文本每行自带协议 scheme, 其余源为裸 ip:port
SCHEMED_TEXT_SOURCES = {"proxifly_raw"}

MULTI_PARAMS = [
    pytest.param(module_path, class_name, name, url,
                 id=name.replace("_", "-"))
    for module_path, class_name, name, url in FETCHER_CLASSES
    if len(PROXY_URLS[name]) > 1
]

# 生产池两次快照中零 CN 条目的源, 默认禁用
DISABLED_BY_REGION = {"fyvri"}


def _load(module_path, class_name):
    module = importlib.import_module(module_path)
    return getattr(module, class_name)


def _make_response(text=""):
    """构造 mock 的 WebRequest 返回对象"""
    resp = MagicMock()
    resp.text = text
    return resp


def _mock_web_request(module_path):
    return patch(module_path + ".WebRequest")


def _fake_get(mapping):
    """按请求 URL 返回不同内容; 值为异常实例时模拟该请求失败"""
    def fake_get(url, **kwargs):
        value = mapping[url]
        if isinstance(value, Exception):
            raise value
        return _make_response(text=value)
    return fake_get


def _assert_valid_proxies(proxies):
    pattern = re.compile(r'^\d{1,3}(?:\.\d{1,3}){3}:\d{2,5}$')
    for p in proxies:
        assert isinstance(p, str)
        assert pattern.match(p), "Invalid proxy format: %s" % p


# --------------- 接口约定测试 ---------------

@pytest.mark.parametrize("module_path,class_name,name,url", PARAMS)
def test_interface(module_path, class_name, name, url):
    cls = _load(module_path, class_name)
    assert issubclass(cls, BaseFetcher)
    assert cls.name == name
    assert cls.url == url
    assert hasattr(cls, "enabled")
    assert isinstance(cls.enabled, bool)
    assert callable(cls.fetch)


@pytest.mark.parametrize("module_path,class_name,name,url", PARAMS)
def test_enabled_flag(module_path, class_name, name, url):
    """零 CN 源默认禁用; 其余源启用"""
    cls = _load(module_path, class_name)
    assert isinstance(cls.enabled, bool)
    if name in DISABLED_BY_REGION:
        assert cls.enabled is False
    else:
        assert cls.enabled is True


def test_fyvri_disabled():
    from fetcher.sources.fyvri import FyvriFetcher
    assert FyvriFetcher.enabled is False


# --------------- 各源逻辑测试 ---------------

@pytest.mark.parametrize("module_path,class_name,name,url", PARAMS)
def test_fetch_parses_text(module_path, class_name, name, url):
    cls = _load(module_path, class_name)
    text = "1.2.3.4:8080\n5.6.7.8:3128\n"
    with _mock_web_request(module_path) as mock_wr:
        mock_wr.return_value.get.return_value = _make_response(text=text)
        result = list(cls().fetch())
    assert result == ["1.2.3.4:8080", "5.6.7.8:3128"]
    _assert_valid_proxies(result)


@pytest.mark.parametrize("module_path,class_name,name,url", PARAMS)
def test_fetch_dedup(module_path, class_name, name, url):
    cls = _load(module_path, class_name)
    text = "1.2.3.4:8080\n1.2.3.4:8080\n5.6.7.8:3128\n1.2.3.4:8080\n"
    with _mock_web_request(module_path) as mock_wr:
        mock_wr.return_value.get.return_value = _make_response(text=text)
        result = list(cls().fetch())
    assert result.count("1.2.3.4:8080") == 1
    assert result.count("5.6.7.8:3128") == 1
    assert len(result) == 2


@pytest.mark.parametrize("module_path,class_name,name,url", PARAMS)
def test_fetch_empty_response(module_path, class_name, name, url):
    cls = _load(module_path, class_name)
    with _mock_web_request(module_path) as mock_wr:
        mock_wr.return_value.get.return_value = _make_response(text="")
        result = list(cls().fetch())
    assert result == []


@pytest.mark.parametrize("module_path,class_name,name,url", PARAMS)
def test_fetch_no_proxy_text(module_path, class_name, name, url):
    cls = _load(module_path, class_name)
    with _mock_web_request(module_path) as mock_wr:
        mock_wr.return_value.get.return_value = _make_response(
            text="<html><body>404: Not Found</body></html>")
        result = list(cls().fetch())
    assert result == []


@pytest.mark.parametrize("module_path,class_name,name,url", PARAMS)
def test_fetch_exception_does_not_raise(module_path, class_name, name, url):
    cls = _load(module_path, class_name)
    with _mock_web_request(module_path) as mock_wr:
        mock_wr.return_value.get.side_effect = RuntimeError("boom")
        result = list(cls().fetch())
    assert result == []


@pytest.mark.parametrize("module_path,class_name,name,url", PARAMS)
def test_request_params(module_path, class_name, name, url):
    """统一 timeout=10, retry_time=1; 依次请求各协议列表"""
    cls = _load(module_path, class_name)
    with _mock_web_request(module_path) as mock_wr:
        mock_wr.return_value.get.return_value = _make_response(text="1.2.3.4:8080")
        list(cls().fetch())
        calls = mock_wr.return_value.get.call_args_list
        assert len(calls) == len(PROXY_URLS[name])
        assert [c[0][0] for c in calls] == [u for _, u in PROXY_URLS[name]]
        for call in calls:
            kwargs = call[1]
            assert kwargs.get("timeout") == 10
            assert kwargs.get("retry_time") == 1


# --------------- socks4/socks5 采集规则 ---------------

@pytest.mark.parametrize("module_path,class_name,name,url", PARAMS)
def test_multi_url_socks_fetch(module_path, class_name, name, url):
    """HTTP 列表输出裸 ip:port; socks5/socks4 列表输出带 scheme 候选"""
    cls = _load(module_path, class_name)
    mapping = {}
    expected = []
    for idx, (scheme, u) in enumerate(PROXY_URLS[name], start=1):
        proxy = "10.0.%d.1:1080" % idx
        if name in SCHEMED_TEXT_SOURCES:
            mapping[u] = "%s://%s\n" % (scheme or "http", proxy)
        else:
            mapping[u] = proxy + "\n"
        if scheme:
            expected.append("%s://%s" % (scheme, proxy))
        else:
            expected.append(proxy)

    with _mock_web_request(module_path) as mock_wr:
        mock_wr.return_value.get.side_effect = _fake_get(mapping)
        result = list(cls().fetch())

    assert result == expected
    assert [c[0][0] for c in mock_wr.return_value.get.call_args_list] == \
        [u for _, u in PROXY_URLS[name]]


@pytest.mark.parametrize("module_path,class_name,name,url", MULTI_PARAMS)
def test_socks_dedup_first_seen_order(module_path, class_name, name, url):
    """同一 ip:port 先到先得: HTTP 优先, 其次 SOCKS5, 最后 SOCKS4"""
    cls = _load(module_path, class_name)
    urls = PROXY_URLS[name]
    http_url, socks5_url, socks4_url = [u for _, u in urls]
    mapping = {
        http_url: "1.2.3.4:8080\n",
        socks5_url: "1.2.3.4:8080\n5.6.7.8:1080\n",
        socks4_url: "1.2.3.4:8080\n5.6.7.8:1080\n9.9.9.9:1080\n",
    }

    with _mock_web_request(module_path) as mock_wr:
        mock_wr.return_value.get.side_effect = _fake_get(mapping)
        result = list(cls().fetch())

    assert result == [
        "1.2.3.4:8080",
        "socks5://5.6.7.8:1080",
        "socks4://9.9.9.9:1080",
    ]


@pytest.mark.parametrize("module_path,class_name,name,url", MULTI_PARAMS)
def test_socks_failure_isolated_from_http_and_other_socks(module_path, class_name, name, url):
    """socks5 请求失败不影响 HTTP 与后续 socks4 列表"""
    cls = _load(module_path, class_name)
    urls = PROXY_URLS[name]
    http_url, socks5_url, socks4_url = [u for _, u in urls]
    mapping = {
        http_url: "1.2.3.4:8080\n",
        socks5_url: RuntimeError("socks5 list unavailable"),
        socks4_url: "5.6.7.8:1080\n",
    }

    with _mock_web_request(module_path) as mock_wr:
        mock_wr.return_value.get.side_effect = _fake_get(mapping)
        result = list(cls().fetch())

    assert result == ["1.2.3.4:8080", "socks4://5.6.7.8:1080"]
    assert len(mock_wr.return_value.get.call_args_list) == 3


# --------------- 个别源的格式差异 ---------------

def test_clarketm_only_http_list():
    """clarketm 仓库无 socks 列表, 只请求 proxy-list-raw.txt"""
    from fetcher.sources.clarketm import ClarketmFetcher
    with patch("fetcher.sources.clarketm.WebRequest") as mock_wr:
        mock_wr.return_value.get.return_value = _make_response(
            text="1.2.3.4:8080\n5.6.7.8:3128\n")
        result = list(ClarketmFetcher().fetch())
    assert result == ["1.2.3.4:8080", "5.6.7.8:3128"]
    calls = mock_wr.return_value.get.call_args_list
    assert len(calls) == 1
    assert calls[0][0][0] == (
        "https://raw.githubusercontent.com/clarketm/proxy-list/"
        "master/proxy-list-raw.txt")


def test_proxifly_raw_strips_http_prefix():
    """proxifly 原始文本行形如 http://ip:port"""
    from fetcher.sources.proxiflyraw import ProxiflyRawFetcher
    text = "http://157.66.16.48:8181\nhttp://96.30.79.84:8081"
    with patch("fetcher.sources.proxiflyraw.WebRequest") as mock_wr:
        mock_wr.return_value.get.return_value = _make_response(text=text)
        result = list(ProxiflyRawFetcher().fetch())
    assert result == ["157.66.16.48:8181", "96.30.79.84:8081"]


def test_proxifly_raw_socks_files_keep_scheme():
    """proxifly socks4/socks5 data.txt 每行自带 scheme, 输出规范化 socks scheme"""
    from fetcher.sources.proxiflyraw import ProxiflyRawFetcher
    urls = dict(PROXY_URLS["proxifly_raw"])
    mapping = {
        urls[None]: "http://1.2.3.4:8080\n",
        urls["socks5"]: "socks5://5.6.7.8:1080\nsk5://6.7.8.9:1080\n",
        urls["socks4"]: "socks4://9.9.9.9:1080\n",
    }
    with patch("fetcher.sources.proxiflyraw.WebRequest") as mock_wr:
        mock_wr.return_value.get.side_effect = _fake_get(mapping)
        result = list(ProxiflyRawFetcher().fetch())
    assert result == [
        "1.2.3.4:8080",
        "socks5://5.6.7.8:1080",
        "socks5://6.7.8.9:1080",
        "socks4://9.9.9.9:1080",
    ]


def test_fyvri_ignores_non_proxy_lines():
    """fyvri 文本可能混有空行/注释等非代理内容"""
    from fetcher.sources.fyvri import FyvriFetcher
    text = "# fresh proxy list\n\n78.156.229.34:1080\n\nabc:def\n160.19.19.31:8080\n"
    with patch("fetcher.sources.fyvri.WebRequest") as mock_wr:
        mock_wr.return_value.get.return_value = _make_response(text=text)
        result = list(FyvriFetcher().fetch())
    assert result == ["78.156.229.34:1080", "160.19.19.31:8080"]
