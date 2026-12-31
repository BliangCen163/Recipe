# 404菜谱 AI 任务执行器（云托管版）
FROM node:22-alpine

# 时区：上海（影响任务日期与日志时间）
RUN apk add tzdata && \
    cp /usr/share/zoneinfo/Asia/Shanghai /etc/localtime && \
    echo Asia/Shanghai > /etc/timezone && \
    apk del tzdata

WORKDIR /app

# 先拷贝依赖定义并安装（用腾讯镜像加速）
COPY package*.json ./
RUN npm config set registry https://mirrors.cloud.tencent.com/npm/ && \
    npm install --only=production && \
    npm cache clean --force

# 拷贝业务代码（.env 不进镜像，密钥走云托管环境变量）
COPY . .

# 健康检查端口：云托管服务端口默认 80（若控制台端口填了别的值，用环境变量 PORT 覆盖）
ENV PORT=80
EXPOSE 80

CMD [ "node", "index.js" ]
