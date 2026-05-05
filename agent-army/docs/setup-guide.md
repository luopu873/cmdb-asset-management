# CMDB多Agent军团 - 部署指南

## 一、环境检查

```bash
# 1. Hermes Agent已安装
hermes --version

# 2. Claude Code已安装（开发总监需要）
claude --version

# 3. tmux已安装
tmux -V

# 4. Python环境
python3 --version
```

## 二、快速启动

```bash
cd /Users/luopu-b/workspace/cmdb/agent-army

# 启动全部Agent
./scripts/start-agent-army.sh

# 查看状态
./scripts/status.sh

# 停止全部Agent
./scripts/stop-agent-army.sh
```

## 三、使用方式

### 方式一：通过总管下达需求

```bash
# 进入总管会话
tmux attach -t cmdb-总管

# 在总管会话中输入需求
"搭建一套CMDB资产管理系统，支持自动发现和拓扑关系"
```

### 方式二：直接向某Agent发送任务

```bash
./scripts/send-task.sh 开发总监 "实现用户登录API接口"
```

### 方式三：通过飞书入口（需配置）

见 feishu-setup.md

## 四、Agent协作流程

```
用户提需求
    ↓
总管收到需求，启动SDLC流程
    ↓
市场总监调研 → 报告给总管
    ↓
总管确认 → 派发给产品总监
    ↓
产品总监出PRD → 用户确认 → 总管通知架构/安全总监
    ↓
架构总监设计 → 安全总监评审 → 总管确认
    ↓
数据总监设计模型 → 开发总监编码(Claude Code)
    ↓
测试总监验收 → 打回修复 → 通过
    ↓
运维总监部署 → 用户UAT → 项目交付
```

## 五、目录结构

```
agent-army/
├── profiles/          # Agent角色配置
├── scripts/           # 启动/停止/状态/任务发送脚本
├── logs/              # 运行日志
└── docs/              # 文档
```

## 六、测试环境

- 管理节点: AlmaLinux-01 (192.168.1.200)
- 目标主机: 192.168.1.102, 192.168.1.103
- 用户/密码: luopu / luopu890!@#
