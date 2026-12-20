FROM python:3.10-alpine

LABEL maintainer="jhao104 <j_hao104@163.com>"

WORKDIR /app

COPY ./requirements.txt .

# timezone, init process and shell (alpine 只有 busybox sh, proxy_pool.sh 需要 bash)
RUN apk add -U tzdata tini bash && \
    cp /usr/share/zoneinfo/Asia/Shanghai /etc/localtime && \
    apk del tzdata

# runtime environment
RUN apk add musl-dev gcc libxml2-dev libxslt-dev && \
    pip install --no-cache-dir -r requirements.txt && \
    apk del gcc musl-dev

COPY . .

# 校验 ip2region 数据文件, 缺失时构建期直接失败, 避免运行时静默回退远程查询
RUN test -s data/ip2region_v4.xdb || (echo "missing data/ip2region_v4.xdb" && exit 1)

# 镜像默认只保留 CN 代理; 构建 CN_ONLY=0 镜像时传 --build-arg CN_ONLY=0
ARG CN_ONLY=1
ENV CN_ONLY=${CN_ONLY}

EXPOSE 5010

ENTRYPOINT ["tini", "--", "bash", "proxy_pool.sh", "start", "--fg"]
