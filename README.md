# Customer Ticket Agent

一个可落地的客服工单 Agent 示例项目。它可以对客户工单做自动分类、优先级判断、情绪识别、升级建议、行动项抽取和回复草稿生成。

项目默认使用本地规则引擎，所以不配置 API key 也能运行。配置 `OPENAI_API_KEY` 并安装可选依赖后，可以切换到 OpenAI 结构化输出模式，让 Agent 生成更强的摘要和回复草稿。

## 能解决什么

- 把大量客服工单自动分到计费、登录、Bug、退款、物流、产品咨询等类别。
- 标记高风险或紧急工单，例如支付异常、账号无法访问、生产环境故障、投诉升级。
- 生成客服可直接修改的回复草稿。
- 输出结构化 JSON，方便接入工单系统、CRM、客服后台或自动化流程。

## 快速开始

```powershell
python -m venv .venv
. .\.venv\Scripts\Activate.ps1
pip install -e ".[dev]"
python -m unittest discover -s tests
```

不安装包时，也可以直接从源码运行：

```powershell
$env:PYTHONPATH = "$PWD\src"
python -m support_ticket_agent.cli analyze --subject "无法登录账号" --body "我已经重置密码三次，仍然无法登录，今天必须处理订单。"
```

## 使用 OpenAI 增强模式

```powershell
pip install -e ".[openai]"
$env:OPENAI_API_KEY = "你的 key"
$env:OPENAI_MODEL = "gpt-4o-mini"
python -m support_ticket_agent.cli analyze --engine openai --subject "重复扣费" --body "我本月被扣了两次费用，请尽快退款。"
```

`--engine auto` 会优先尝试 OpenAI；如果没有安装依赖、没有 key 或请求失败，会回退到本地规则引擎。

## 批量处理

```powershell
$env:PYTHONPATH = "$PWD\src"
python -m support_ticket_agent.cli batch --input examples/tickets.jsonl --output decisions.jsonl
```

## 启动 API 服务

```powershell
pip install -e ".[api]"
uvicorn support_ticket_agent.app:app --reload
```

请求示例：

```json
{
  "id": "T-1001",
  "customer_name": "Lin",
  "email": "lin@example.com",
  "subject": "重复扣费",
  "body": "我本月被扣了两次费用，请尽快退款。"
}
```

接口：

- `GET /health`
- `POST /tickets/analyze`

## 输出字段

- `category`: 工单类别
- `priority`: 优先级
- `sentiment`: 客户情绪
- `summary`: 工单摘要
- `reply_draft`: 回复草稿
- `action_items`: 后续动作
- `escalation_team`: 建议升级团队
- `confidence`: 置信度
- `tags`: 便于系统过滤的标签

## 项目结构

```text
src/support_ticket_agent/
  agent.py      # Agent 编排，支持 rules/openai/auto
  app.py        # FastAPI 接口
  cli.py        # 命令行入口
  models.py     # 工单和决策数据结构
  rules.py      # 本地规则引擎
tests/
  test_rules.py
examples/
  tickets.jsonl
```

## 生产化建议

- 接入真实工单系统 webhook，将 `TicketDecision` 写回工单字段。
- 加入知识库检索，把产品政策、退款规则、SLA 规则注入 Agent。
- 对 `priority=urgent` 或 `escalation_team` 非空的工单触发 Slack/邮件通知。
- 对回复草稿增加人工确认流，避免 Agent 直接承诺退款、赔偿或法律结论。
