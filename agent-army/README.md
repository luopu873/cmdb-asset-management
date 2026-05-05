# CMDB多Agent军团

基于 Hermes Agent + Kimi K2.6 + 本地Claude Code 的CMDB资产管理系统自动化研发军团

## 架构概览

```
用户(飞书/终端)
    ↓
Hermes_总管 (任务调度)
    ↓
├── 市场总监 → 调研报告
├── 产品总监 → PRD文档
├── 架构总监 → 技术架构
├── 安全总监 → 安全方案
├── 数据总监 → 数据模型
├── 开发总监 → 代码实现 (Claude Code)
├── 测试总监 → 测试报告
└── 运维总监 → 部署交付
```

## 快速开始

### 1. 环境准备

```bash
# 确保依赖已安装
hermes --version       # Hermes Agent v0.12.0+
claude --version       # Claude Code 2.1+
tmux -V                # tmux 3.6+
```

### 2. 启动军团

```bash
cd /Users/luopu-b/workspace/cmdb/agent-army

# 启动所有Agent
./scripts/start-agent-army.sh

# 查看状态
./scripts/status.sh
```

### 3. 下达需求

```bash
# 方式一：直接进入总管
./scripts/send-task.sh 总管 "搭建CMDB系统，支持自动发现和拓扑关系"

# 方式二：通过协调器执行完整SDLC
./scripts/coordinator.sh full "搭建CMDB系统"

# 方式三：单独指派某个阶段
./scripts/coordinator.sh phase 开发 "实现用户认证模块"
```

## 目录结构

```
agent-army/
├── profiles/              # 9个Agent的角色配置
│   ├── 总管.json
│   ├── 市场总监.json
│   ├── 产品总监.json
│   ├── 架构总监.json
│   ├── 安全总监.json
│   ├── 数据总监.json
│   ├── 开发总监.json
│   ├── 测试总监.json
│   └── 运维总监.json
├── scripts/
│   ├── start-agent-army.sh     # 启动全部Agent
│   ├── stop-agent-army.sh      # 停止全部Agent
│   ├── status.sh               # 查看Agent状态
│   ├── send-task.sh            # 向单个Agent发送任务
│   ├── coordinator.sh          # 总管协调器
│   └── dev-claude-bridge.sh    # 开发总监-Claude桥接
├── logs/                  # 运行日志
├── docs/
│   └── setup-guide.md       # 详细部署指南
└── README.md              # 本文件
```

## Agent列表

| Agent | 角色 | 职责 | 执行引擎 |
|-------|------|------|----------|
| 总管 | 项目经理 | 任务调度、进度盯防 | Hermes |
| 市场总监 | 调研分析 | 行业对标、技术选型 | Hermes |
| 产品总监 | 产品经理 | PRD设计、功能规划 | Hermes |
| 架构总监 | 架构师 | 技术架构、模块划分 | Hermes |
| 安全总监 | 安全专家 | 安全方案、合规审计 | Hermes |
| 数据总监 | 数据架构 | 数据模型、迁移脚本 | Hermes |
| 开发总监 | 首席工程师 | 代码实现、单元测试 | Hermes + Claude Code |
| 测试总监 | QA工程师 | 测试验收、Bug追踪 | Hermes |
| 运维总监 | DevOps | 部署交付、监控告警 | Hermes |

## 工作流程

```
用户提需求
    ↓
总管拆解任务
    ↓
市场总监调研 → 报告确认
    ↓
产品总监出PRD → 用户确认
    ↓
架构总监 + 安全总监 并行设计
    ↓
数据总监建模
    ↓
开发总监编码 (Claude Code 7x24)
    ↓
测试总监验收 → 打回修复 → 通过
    ↓
运维总监部署
    ↓
用户UAT → 项目交付
```

## 测试环境

| 节点 | IP | 角色 |
|------|-----|------|
| AlmaLinux-01 | 192.168.1.200 | 管理节点 |
| 目标主机1 | 192.168.1.102 | 被管理节点 |
| 目标主机2 | 192.168.1.103 | 被管理节点 |

凭证: luopu / luopu890!@#

## 常用命令

```bash
# 查看某Agent实时输出
tmux attach -t cmdb-总管

# 向总管发送消息
tmux send-keys -t cmdb-总管 "你好，请开始工作" Enter

# 查看所有tmux会话
tmux ls

# 杀死某个Agent并重启
tmux kill-session -t cmdb-开发总监
./scripts/start-agent-army.sh 开发总监
```

## 注意事项

1. 每个Agent运行在独立的tmux会话中，断网/重启不会丢失上下文
2. 开发总监通过桥接脚本控制本地Claude Code
3. 关键节点（PRD、架构、UAT）需要用户确认
4. 建议结合飞书机器人实现外部接入
