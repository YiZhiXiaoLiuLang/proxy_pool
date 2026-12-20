# -*- coding: utf-8 -*-
"""
-------------------------------------------------
   File Name：     regionHelper.py
   Description :   本地 IP 地区解析(ip2region xdb)
   Author :        JHao
   date：          2026/12/05
-------------------------------------------------
   Change Activity:
                   2026/12/05: 新增 ip2region 本地解析, 失败回退 api.ip.sb
                   2026/12/19: 新增 xdb 前四段信息(国家|省份|城市|ISP)提取 getIsp/getRegionInfo
-------------------------------------------------
"""
__author__ = 'JHao'

import os
import threading

from handler.logHandler import LogHandler

logger = LogHandler("region")

# ip2region v4 xdb 默认路径, 可通过 IP2REGION_DB 环境变量覆盖
DEFAULT_DB_PATH = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
    "data", "ip2region_v4.xdb")

_searcher = None
_searcher_lock = threading.Lock()
_loaded = False

# ip2region 返回 country 多为中文或英文全称, 统一映射到 ISO 两位代码
COUNTRY_MAP = {
    "中国": "CN", "香港": "HK", "澳门": "MO", "台湾": "TW",
    "美国": "US", "日本": "JP", "韩国": "KR", "新加坡": "SG",
    "印度": "IN", "印度尼西亚": "ID", "菲律宾": "PH", "越南": "VN",
    "泰国": "TH", "马来西亚": "MY", "土耳其": "TR", "俄罗斯": "RU",
    "乌克兰": "UA", "德国": "DE", "法国": "FR", "英国": "GB",
    "荷兰": "NL", "巴西": "BR", "墨西哥": "MX", "阿根廷": "AR",
    "哥伦比亚": "CO", "智利": "CL", "秘鲁": "PE", "厄瓜多尔": "EC",
    "委内瑞拉": "VE", "埃及": "EG", "南非": "ZA", "尼日利亚": "NG",
    "喀麦隆": "CM", "肯尼亚": "KE", "津巴布韦": "ZW", "孟加拉国": "BD",
    "巴基斯坦": "PK", "斯里兰卡": "LK", "澳大利亚": "AU", "加拿大": "CA",
    "CHINA": "CN", "UNITED STATES": "US", "UNITED KINGDOM": "GB",
    "KOREA": "KR", "SOUTH KOREA": "KR", "RUSSIA": "RU",
    "GERMANY": "DE", "FRANCE": "FR", "NETHERLANDS": "NL",
    "SINGAPORE": "SG", "JAPAN": "JP", "INDIA": "IN",
    "INDONESIA": "ID", "PHILIPPINES": "PH", "VIET NAM": "VN",
    "VIETNAM": "VN", "THAILAND": "TH", "MALAYSIA": "MY",
    "TURKEY": "TR", "TURKIYE": "TR", "TÜRKIYE": "TR",
    "UKRAINE": "UA", "BRAZIL": "BR", "MEXICO": "MX",
    "ARGENTINA": "AR", "COLOMBIA": "CO", "CHILE": "CL",
    "PERU": "PE", "ECUADOR": "EC", "VENEZUELA": "VE",
    "EGYPT": "EG", "SOUTH AFRICA": "ZA", "NIGERIA": "NG",
    "CAMEROON": "CM", "KENYA": "KE", "ZIMBABWE": "ZW",
    "BANGLADESH": "BD", "PAKISTAN": "PK", "SRI LANKA": "LK",
    "AUSTRALIA": "AU", "CANADA": "CA", "NEW ZEALAND": "NZ",
    "HONG KONG": "HK", "TAIWAN": "TW", "MACAU": "MO",
    "SPAIN": "ES", "ITALY": "IT", "PORTUGAL": "PT",
    "GREECE": "GR", "SWEDEN": "SE", "SWITZERLAND": "CH",
    "AUSTRIA": "AT", "BELGIUM": "BE", "DENMARK": "DK",
    "NORWAY": "NO", "FINLAND": "FI", "IRELAND": "IE",
    "POLAND": "PL", "CZECHIA": "CZ", "CZECH REPUBLIC": "CZ",
    "HUNGARY": "HU", "ROMANIA": "RO", "BULGARIA": "BG",
    "LATVIA": "LV", "LITHUANIA": "LT", "SLOVENIA": "SI",
    "CROATIA": "HR", "SERBIA": "RS", "SLOVAKIA": "SK",
    "ESTONIA": "EE", "BELARUS": "BY", "MOLDOVA": "MD",
    "GEORGIA": "GE", "ARMENIA": "AM", "AZERBAIJAN": "AZ",
    "UZBEKISTAN": "UZ", "KAZAKHSTAN": "KZ", "MONGOLIA": "MN",
    "NEPAL": "NP", "MYANMAR": "MM", "CAMBODIA": "KH",
    "LAOS": "LA", "BRUNEI": "BN", "AFGHANISTAN": "AF",
    "IRAN": "IR", "IRAQ": "IQ", "ISRAEL": "IL",
    "JORDAN": "JO", "LEBANON": "LB", "SYRIA": "SY",
    "YEMEN": "YE", "SAUDI ARABIA": "SA",
    "UNITED ARAB EMIRATES": "AE", "QATAR": "QA",
    "KUWAIT": "KW", "OMAN": "OM", "BAHRAIN": "BH",
    "ALGERIA": "DZ", "TUNISIA": "TN", "MOROCCO": "MA",
    "LIBYA": "LY", "SUDAN": "SD", "ETHIOPIA": "ET",
    "TANZANIA": "TZ", "UGANDA": "UG", "GHANA": "GH",
    "SENEGAL": "SN", "IVORY COAST": "CI", "COTE D'IVOIRE": "CI",
    "BURKINA FASO": "BF", "MALI": "ML", "TOGO": "TG",
    "BENIN": "BJ", "GABON": "GA", "CONGO": "CG",
    "DR CONGO": "CD", "RWANDA": "RW", "BURUNDI": "BI",
    "MALAWI": "MW", "MADAGASCAR": "MG", "MAURITIUS": "MU",
    "MOZAMBIQUE": "MZ", "ANGOLA": "AO", "ZAMBIA": "ZM",
    "BOTSWANA": "BW", "NAMIBIA": "NA", "EQUATORIAL GUINEA": "GQ",
    "PANAMA": "PA", "COSTA RICA": "CR", "GUATEMALA": "GT",
    "HONDURAS": "HN", "EL SALVADOR": "SV", "NICARAGUA": "NI",
    "CUBA": "CU", "JAMAICA": "JM", "HAITI": "HT",
    "DOMINICAN REPUBLIC": "DO", "PUERTO RICO": "PR",
    "TRINIDAD AND TOBAGO": "TT", "BOLIVIA": "BO",
    "PARAGUAY": "PY", "URUGUAY": "UY", "GUYANA": "GY",
    "SURINAME": "SR",
}


def _get_searcher():
    """惰性加载 xdb 到内存, 加载失败返回 None(回退远程查询)"""
    global _searcher, _loaded
    if _loaded:
        return _searcher
    with _searcher_lock:
        if _loaded:
            return _searcher
        _loaded = True
        path = os.getenv("IP2REGION_DB", DEFAULT_DB_PATH)
        if not os.path.exists(path):
            logger.warning("ip2region db not found: %s, fallback to api.ip.sb" % path)
            return None
        try:
            from ip2region.searcher import new_with_buffer
            import ip2region.util as util
            with open(path, "rb") as fh:
                data = fh.read()
            _searcher = new_with_buffer(util.IPv4, data)
            logger.info("ip2region loaded: %s (%d bytes)" % (path, len(data)))
        except Exception as e:
            logger.error("ip2region load error: %s" % e)
            _searcher = None
        return _searcher


def _to_country_code(country):
    """ip2region country 可能是中文或英文全称, 统一成大写两位代码"""
    country = (country or "").strip()
    if not country or country == "0":
        return ""
    key = country.upper()
    if key in COUNTRY_MAP:
        return COUNTRY_MAP[key]
    if len(country) == 2 and country.isalpha():
        return key
    return key


def _search_xdb(ip):
    """仅从本地 ip2region xdb 查询, 不可用或异常返回空串"""
    searcher = _get_searcher()
    if searcher is None:
        return ""
    try:
        return searcher.search(ip)
    except Exception as e:
        logger.error("ip2region search %s error: %s" % (ip, e))
        return ""


def _parse_xdb_result(result):
    """解析 xdb 结果, 返回 (国家代码, 前四段信息); 无法识别时返回空"""
    parts = str(result or "").split("|")
    if not parts:
        return "", ""
    code = _to_country_code(parts[0])
    if not code:
        return "", ""
    # 前四段为 国家|省份|城市|ISP, 保持 | 分割原样返回
    return code, "|".join(parts[:4])


def getRegionInfo(ip):
    """
    返回 (国家代码, xdb 前四段信息), 例如 ("CN", "中国|江苏省|南京市|南京新锋信息")
    本地 xdb 不可用或查不到时, 国家代码回退 api.ip.sb, 信息为空
    """
    result = _search_xdb(ip)
    if result:
        code, info = _parse_xdb_result(result)
        if code:
            return code, info

    # 本地库不可用或查不到时回退远程
    try:
        from util.webRequest import WebRequest
        r = WebRequest().get(
            "https://api.ip.sb/geoip/%s" % ip, timeout=3, retry_time=1)
        return (r.json or {}).get("country_code") or "error", ""
    except Exception as e:
        logger.error("region fallback %s error: %s" % (ip, e))
        return "error", ""


def getRegion(ip):
    """
    返回 ip 的国家代码, 例如 CN / US / HK;
    本地库不可用时回退 api.ip.sb; 均失败返回 "error"
    """
    return getRegionInfo(ip)[0]


def getIsp(ip):
    """
    仅从本地 xdb 提取前四段信息(国家|省份|城市|ISP),
    例如 中国|江苏省|南京市|南京新锋信息; xdb 不可用或查不到返回 ""
    """
    result = _search_xdb(ip)
    if not result:
        return ""
    return _parse_xdb_result(result)[1]
