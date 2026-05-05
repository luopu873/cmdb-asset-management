# 飞书机器人集成指南

## 一、创建飞书机器人

1. 进入飞书开发者平台: https://open.feishu.cn/
2. 创建企业自建应用
3. 获取 **App ID** 和 **App Secret**
4. 开启机器人能力:
   - 消息事件
   - 群聊消息
   - 单聊消息

## 二、配置Hermes Gateway

```bash
# 启动飞书平台配置向导
hermes gateway setup

# 选择 Feishu，填入:
# - App ID
# - App Secret
# - Encrypt Key (如果开启了加密)
# - Verification Token
```

## 三、配置多Agent飞书身份

每个Agent需要一个独立的飞书机器人身份:

| Agent | 飞书机器人名称 | 用途 |
|-------|-------------|------|
| 总管 | Hermes_总管 | 接收用户需求，协调全流程 |
| 市场总监 | Hermes_市场总监 | 接收调研任务，发送报告 |
| 产品总监 | Hermes_产品总监 | 接收PRD任务，@用户确认 |
| 架构总监 | Hermes_架构总监 | 接收架构设计任务 |
| 安全总监 | Hermes_安全总监 | 接收安全评审任务 |
| 数据总监 | Hermes_数据总监 | 接收数据模型任务 |
| 开发总监 | Hermes_开发总监 | 接收开发任务 |
| 测试总监 | Hermes_测试总监 | 接收测试任务 |
| 运维总监 | Hermes_运维总监 | 接收部署任务 |

## 四、配置文件示例

在 `~/.hermes/config.yaml` 中添加:

```yaml
gateway:
  enabled: true
  platforms:
    feishu:
      - name: 总管
        app_id: cli_xxxxx
        app_secret: xxxxx
        encrypt_key: xxxxx
        verification_token: xxxxx
      - name: 开发总监
        app_id: cli_xxxxx
        app_secret: xxxxx
        # ...
```

## 五、启动Gateway

```bash
# 前台运行（调试）
hermes gateway run

# 后台服务
hermes gateway install
hermes gateway start
hermes gateway status
```

## 六、使用方式

1. 在飞书中 @Hermes_总管
2. 发送需求: "搭建一套CMDB系统"
3. 总管自动调度其他Agent
4. 关键节点会@你确认

## 七、Webhook通知

Agent可以通过飞书Webhook发送消息:

```bash
# 获取Webhook地址
# 在飞书群设置 → 添加机器人 → 自定义机器人 → Webhook

# Hermes中使用
curl -X POST -H "Content-Type: application/json" \
  -d '{"msg_type":"text","content":{"text":"测试消息"}}' \
  https://open.feishu.cn/open-apis/bot/v2/hook/xxxxx
```
