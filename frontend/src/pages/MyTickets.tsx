import { Table, Tag, Typography } from "antd";
import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { getMyTickets } from "../api/client";
import type { Ticket } from "../types";

const statusColors: Record<string, string> = {
  pending: "orange",
  processing: "blue",
  resolved: "green",
  closed: "default"
};

export default function MyTickets() {
  const [tickets, setTickets] = useState<Ticket[]>([]);
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    setLoading(true);
    getMyTickets()
      .then(setTickets)
      .finally(() => setLoading(false));
  }, []);

  return (
    <div className="page-stack">
      <header className="page-heading">
        <Typography.Title level={2}>我的工单</Typography.Title>
        <Typography.Text type="secondary">查看未解决问题的客服处理状态。</Typography.Text>
      </header>
      <section className="workspace-panel">
        <Table
          rowKey="id"
          loading={loading}
          dataSource={tickets}
          pagination={{ pageSize: 8 }}
          columns={[
            {
              title: "标题",
              dataIndex: "title",
              render: (value: string, record) => <Link to={`/tickets/${record.id}`}>{value}</Link>
            },
            { title: "分类", dataIndex: "category", width: 110 },
            {
              title: "状态",
              dataIndex: "status",
              width: 120,
              render: (value: string) => <Tag color={statusColors[value] ?? "default"}>{value}</Tag>
            },
            { title: "客服回复", dataIndex: "admin_reply", ellipsis: true },
            { title: "更新时间", dataIndex: "updated_at", width: 190 }
          ]}
        />
      </section>
    </div>
  );
}

