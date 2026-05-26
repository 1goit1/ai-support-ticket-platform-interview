import { Alert, Button, Divider, Input, List, Space, Tag, Typography, message } from "antd";
import { CheckCircle2, Send, TicketPlus, XCircle } from "lucide-react";

import type { ChatResult } from "../types";


const { TextArea } = Input;


interface ChatProps {
  question: string;
  result: ChatResult | null;
  loading: boolean;
  feedbackLoading: boolean;
  onQuestionChange: (value: string) => void;
  onAsk: () => Promise<void>;
  onFeedback: (resolved: boolean) => Promise<void>;
}


function getGuardrailTagColor(result: ChatResult) {
  if (result.guardrail.risk_level === "high") {
    return "red";
  }
  if (result.guardrail.risk_level === "medium") {
    return "gold";
  }
  return "blue";
}


function getGuardrailAlertType(result: ChatResult): "success" | "info" | "warning" {
  if (result.guardrail.risk_level === "high") {
    return "warning";
  }
  if (result.guardrail.risk_level === "medium") {
    return "info";
  }
  return "success";
}


export default function Chat({
  question,
  result,
  loading,
  feedbackLoading,
  onQuestionChange,
  onAsk,
  onFeedback,
}: ChatProps) {
  async function handleAsk() {
    if (!question.trim()) {
      message.warning("请输入问题");
      return;
    }
    await onAsk();
  }

  return (
    <div className="page-stack">
      <header className="page-heading">
        <Typography.Title level={2}>智能客服</Typography.Title>
        <Typography.Text type="secondary">
          输入扫地机器人售后问题，系统会先经过动态防护栏校验，再基于知识库生成答复。
        </Typography.Text>
      </header>

      <section className="workspace-panel">
        <TextArea
          value={question}
          onChange={(event) => onQuestionChange(event.target.value)}
          autoSize={{ minRows: 4, maxRows: 8 }}
          placeholder="例如：扫地机器人连不上 Wi-Fi 怎么办？"
        />
        <div className="panel-actions">
          <Button type="primary" icon={<Send size={16} />} loading={loading} onClick={handleAsk}>
            提交问题
          </Button>
        </div>
      </section>

      {result ? (
        <section className="workspace-panel answer-panel">
          <Space wrap>
            <Tag color={result.need_ticket ? "orange" : "green"}>
              {result.need_ticket ? "建议转人工" : "可先自助处理"}
            </Tag>
            <Tag>置信度 {(result.confidence * 100).toFixed(0)}%</Tag>
            <Tag>{result.latency_ms} ms</Tag>
            <Tag color={getGuardrailTagColor(result)}>防护栏：{result.guardrail.action}</Tag>
          </Space>
          <Alert showIcon type={getGuardrailAlertType(result)} message={result.guardrail.message} />
          <Typography.Paragraph className="answer-text">{result.answer}</Typography.Paragraph>
          <Divider />
          <Typography.Title level={4}>知识来源</Typography.Title>
          {result.sources.length > 0 ? (
            <List
              dataSource={result.sources}
              renderItem={(source) => (
                <List.Item>
                  <List.Item.Meta
                    title={`${source.rank}. ${source.document_title} · 相似度 ${(source.score * 100).toFixed(0)}%`}
                    description={source.preview}
                  />
                </List.Item>
              )}
            />
          ) : (
            <Alert type="warning" showIcon message="没有命中有效知识片段，建议补充信息或直接创建工单。" />
          )}
          <div className="panel-actions">
            <Button icon={<CheckCircle2 size={16} />} loading={feedbackLoading} onClick={() => onFeedback(true)}>
              已解决
            </Button>
            <Button
              danger
              icon={result.need_ticket ? <TicketPlus size={16} /> : <XCircle size={16} />}
              loading={feedbackLoading}
              onClick={() => onFeedback(false)}
            >
              未解决，创建工单
            </Button>
          </div>
        </section>
      ) : null}
    </div>
  );
}
