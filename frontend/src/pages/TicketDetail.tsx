import { Button, Descriptions, Input, Select, Space, Tag, Typography, message } from "antd";
import { Save } from "lucide-react";
import { useEffect, useState } from "react";
import { useParams } from "react-router-dom";
import { getTicket, replyTicket, updateTicket } from "../api/client";
import type { Ticket } from "../types";

const { TextArea } = Input;

const statusColors: Record<string, string> = {
  pending: "orange",
  processing: "blue",
  resolved: "green",
  closed: "default"
};

interface TicketDetailProps {
  isAdmin: boolean;
}

export default function TicketDetail({ isAdmin }: TicketDetailProps) {
  const { id } = useParams();
  const [ticket, setTicket] = useState<Ticket | null>(null);
  const [reply, setReply] = useState("");
  const [status, setStatus] = useState("resolved");
  const [loading, setLoading] = useState(false);

  async function refresh() {
    if (!id) {
      return;
    }
    const data = await getTicket(Number(id));
    setTicket(data);
    setReply(data.admin_reply ?? "");
    setStatus(data.status);
  }

  useEffect(() => {
    void refresh();
  }, [id]);

  async function handleSave() {
    if (!ticket) {
      return;
    }
    setLoading(true);
    try {
      if (reply.trim()) {
        const updated = await replyTicket(ticket.id, reply.trim(), status);
        setTicket(updated);
      } else {
        const updated = await updateTicket(ticket.id, { status });
        setTicket(updated);
      }
      message.success("工单已更新");
    } catch (error) {
      message.error(error instanceof Error ? error.message : "更新失败");
    } finally {
      setLoading(false);
    }
  }

  if (!ticket) {
    return <div className="workspace-panel">加载中...</div>;
  }

  return (
    <div className="page-stack">
      <header className="page-heading">
        <Typography.Title level={2}>工单详情 #{ticket.id}</Typography.Title>
        <Typography.Text type="secondary">查看用户问题、AI 初始答复和人工处理结果。</Typography.Text>
      </header>

      <section className="workspace-panel">
        <Descriptions column={1} bordered size="small">
          <Descriptions.Item label="标题">{ticket.title}</Descriptions.Item>
          <Descriptions.Item label="分类">{ticket.category}</Descriptions.Item>
          <Descriptions.Item label="优先级">{ticket.priority}</Descriptions.Item>
          <Descriptions.Item label="状态">
            <Tag color={statusColors[ticket.status] ?? "default"}>{ticket.status}</Tag>
          </Descriptions.Item>
          <Descriptions.Item label="用户描述">{ticket.description}</Descriptions.Item>
          <Descriptions.Item label="AI 初始答复">{ticket.ai_answer}</Descriptions.Item>
          <Descriptions.Item label="客服回复">{ticket.admin_reply || "暂无"}</Descriptions.Item>
        </Descriptions>
      </section>

      {isAdmin ? (
        <section className="workspace-panel">
          <Typography.Title level={4}>人工处理</Typography.Title>
          <TextArea value={reply} onChange={(event) => setReply(event.target.value)} autoSize={{ minRows: 4 }} />
          <div className="panel-actions">
            <Space>
              <Select
                value={status}
                style={{ width: 140 }}
                onChange={setStatus}
                options={[
                  { label: "待处理", value: "pending" },
                  { label: "处理中", value: "processing" },
                  { label: "已解决", value: "resolved" },
                  { label: "已关闭", value: "closed" }
                ]}
              />
              <Button type="primary" icon={<Save size={16} />} loading={loading} onClick={handleSave}>
                保存处理结果
              </Button>
            </Space>
          </div>
        </section>
      ) : null}
    </div>
  );
}

