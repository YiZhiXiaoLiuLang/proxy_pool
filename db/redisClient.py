# -*- coding: utf-8 -*-
"""
-----------------------------------------------------
   File Name：     redisClient.py
   Description :   封装Redis相关操作
   Author :        JHao
   date：          2019/8/9
------------------------------------------------------
   Change Activity:
                   2019/08/09: 封装Redis相关操作
                   2020/06/23: 优化pop方法, 改用hscan命令
                   2021/05/26: 区别http/https代理
                   2026/11/14: 新增按来源采集统计的读写
                   2026/12/19: 支持按代理类型过滤(http/https/socks4/socks5)
------------------------------------------------------
"""
__author__ = 'JHao'

from redis.exceptions import TimeoutError, ConnectionError, ResponseError
from redis.connection import BlockingConnectionPool
from handler.logHandler import LogHandler
from helper.proxyType import (INVALID_PROXY_TYPE,
                              PROXY_TYPE_HTTP, PROXY_TYPE_HTTPS,
                              PROXY_TYPE_SOCKS4, PROXY_TYPE_SOCKS5,
                              proxyTypeFromJson, resolveFilterType)
from random import choice
from redis import Redis
import json


class RedisClient(object):
    """
    Redis client

    Redis中代理存放的结构为hash：
    key为ip:port, value为代理属性的字典;

    """

    def __init__(self, **kwargs):
        """
        init
        :param host: host
        :param port: port
        :param password: password
        :param db: db
        :return:
        """
        self.name = ""
        # 支持 ACL 用户名: DB_CONN 形如 redis://user:pass@host:port/db
        # 不再丢弃 username, 否则 default 用户被禁用时无法认证
        username = kwargs.pop("username", None)
        if username:
            kwargs["username"] = username
        self.__conn = Redis(connection_pool=BlockingConnectionPool(decode_responses=True,
                                                                   timeout=5,
                                                                   socket_timeout=5,
                                                                   protocol=2,
                                                                   **kwargs))

    def get(self, https=False, proxy_type=None):
        """
        返回一个代理
        :param https: 旧参数, True 只取 https 类型; False 不过滤类型
        :param proxy_type: 按类型过滤(http/https/socks4/socks5, 支持 sk4/sk5)
        :return:
        """
        filter_type = resolveFilterType(https, proxy_type)
        if filter_type is None:
            # 不过滤类型时保持原逻辑: 直接随机取 key, 不解析 JSON
            keys = self.__conn.hkeys(self.name)
            if not keys:
                return None
            return self.__conn.hget(self.name, choice(keys))
        if filter_type == INVALID_PROXY_TYPE:
            return None
        items = self.__conn.hvals(self.name)
        proxies = [x for x in items if proxyTypeFromJson(x) == filter_type]
        return choice(proxies) if proxies else None

    def put(self, proxy_obj):
        """
        将代理放入hash, 使用changeTable指定hash name
        :param proxy_obj: Proxy obj
        :return:
        """
        data = self.__conn.hset(self.name, proxy_obj.proxy, proxy_obj.to_json)
        return data

    def pop(self, https=False, proxy_type=None):
        """
        弹出一个代理
        :return: 代理 JSON 字符串
        """
        proxy = self.get(https, proxy_type)
        if proxy:
            try:
                proxy_key = json.loads(proxy).get("proxy", "")
            except (ValueError, TypeError):
                proxy_key = ""
            if proxy_key:
                self.__conn.hdel(self.name, proxy_key)
        return proxy if proxy else None

    def delete(self, proxy_str):
        """
        移除指定代理, 使用changeTable指定hash name
        :param proxy_str: proxy str
        :return:
        """
        return self.__conn.hdel(self.name, proxy_str)

    def exists(self, proxy_str):
        """
        判断指定代理是否存在, 使用changeTable指定hash name
        :param proxy_str: proxy str
        :return:
        """
        return self.__conn.hexists(self.name, proxy_str)

    def update(self, proxy_obj):
        """
        更新 proxy 属性
        :param proxy_obj:
        :return:
        """
        return self.__conn.hset(self.name, proxy_obj.proxy, proxy_obj.to_json)

    def getAll(self, https=False, proxy_type=None):
        """
        字典形式返回所有代理, 使用changeTable指定hash name
        :param https: 旧参数, True 只取 https 类型
        :param proxy_type: 按类型过滤(http/https/socks4/socks5)
        :return:
        """
        items = self.__conn.hvals(self.name)
        filter_type = resolveFilterType(https, proxy_type)
        if filter_type is None:
            return items
        if filter_type == INVALID_PROXY_TYPE:
            return []
        return [x for x in items if proxyTypeFromJson(x) == filter_type]

    def clear(self):
        """
        清空所有代理, 使用changeTable指定hash name
        :return:
        """
        return self.__conn.delete(self.name)

    def getCount(self):
        """
        返回代理数量与各类型分布
        :return:
        """
        proxies = self.getAll(https=False)
        counts = {PROXY_TYPE_HTTP: 0, PROXY_TYPE_HTTPS: 0,
                  PROXY_TYPE_SOCKS4: 0, PROXY_TYPE_SOCKS5: 0}
        for raw in proxies:
            proxy_type = proxyTypeFromJson(raw)
            if proxy_type in counts:
                counts[proxy_type] += 1
        return {"total": len(proxies),
                "http": counts[PROXY_TYPE_HTTP],
                "https": counts[PROXY_TYPE_HTTPS],
                "socks4": counts[PROXY_TYPE_SOCKS4],
                "socks5": counts[PROXY_TYPE_SOCKS5]}

    def changeTable(self, name):
        """
        切换操作对象
        :param name:
        :return:
        """
        self.name = name

    def putSourceStat(self, stat_dict):
        """
        保存各源采集统计, 存放在独立hash: <TABLE_NAME>:source_stat
        :param stat_dict: {source: {fetched, valid, last_fetch_time}}
        :return:
        """
        if not stat_dict:
            return
        stat_key = "%s:source_stat" % self.name
        mapping = {source: json.dumps(stat, ensure_ascii=False)
                   for source, stat in stat_dict.items()}
        return self.__conn.hset(stat_key, mapping=mapping)

    def getSourceStat(self):
        """
        读取各源采集统计
        :return: {source: {fetched, valid, last_fetch_time}}
        """
        stat_key = "%s:source_stat" % self.name
        items = self.__conn.hgetall(stat_key)
        result = {}
        for source, value in items.items():
            try:
                result[source] = json.loads(value)
            except (ValueError, TypeError):
                continue
        return result

    def putSpeedStat(self, events):
        """
        保存校验时间戳列表, 存放在独立hash: <TABLE_NAME>:speed_stat
        :param events: 时间戳列表(最近10分钟)
        :return:
        """
        stat_key = "%s:speed_stat" % self.name
        return self.__conn.hset(stat_key, "events", json.dumps(list(events)))

    def getSpeedStat(self):
        """
        读取校验时间戳列表
        :return: 时间戳列表, 无数据返回 []
        """
        stat_key = "%s:speed_stat" % self.name
        value = self.__conn.hget(stat_key, "events")
        if not value:
            return []
        try:
            data = json.loads(value)
        except (ValueError, TypeError):
            return []
        return data if isinstance(data, list) else []

    def test(self):
        log = LogHandler('redis_client')
        try:
            self.getCount()
        except TimeoutError as e:
            log.error('redis connection time out: %s' % str(e), exc_info=True)
            return e
        except ConnectionError as e:
            log.error('redis connection error: %s' % str(e), exc_info=True)
            return e
        except ResponseError as e:
            log.error('redis connection error: %s' % str(e), exc_info=True)
            return e


