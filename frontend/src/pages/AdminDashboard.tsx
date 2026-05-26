import {
  Button,
  Col,
  Form,
  Input,
  Row,
  Select,
  Space,
  Statistic,
  Table,
  Tabs,
  Tag,
  Typography,
  Upload,
  message
} from "antd";
import type { UploadFile } from "antd/es/upload/interface";
import { RefreshCw, UploadCloud } from "lucide-react";
import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { getDocuments, getMetricsOverview, getTickets, uploadDocument } from "../api/client";
import type { DocumentItem, MetricsOverview, Ticket } from "../types";

const statusColors: Record<string, string> = {
  pending: "orange",
  processing: "blue",
  resolved: "green",
  closed: "default",
  indexed: "green",
  failed: "red"
};

export default function AdminDashboard() {
  const [metrics, setMetrics] = useState<MetricsOverview | null>(null);
  const [tickets, setTickets] = useState<Ticket[]>([]);
  const [documents, setDocuments] = useState<DocumentItem[]>([]);
  const [fileList, setFileList] = useState<UploadFile[]>([]);
  const [loading, setLoading] = useState(false);
  const [uploading, setUploading] = useState(false);

  async function refresh() {
    setLoading(true);
    try {
      const [metricsData, ticketData, documentData] = await Promise.all([
        getMetricsOverview(),
        getTickets(),
        getDocuments()
      ]);
      setMetrics(metricsData);
      setTickets(ticketData);
      setDocuments(documentData);
    } catch (error) {
      message.error(error instanceof Error ? error.message : "加载后台数据失败");
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    void refresh();
  }, []);

  async function handleUpload(values: { title: string; doc_type: string }) {
    const rawFile = fileList[0]?.originFileObj;
    if (!rawFile) {
      message.warning("请先选择文档");
      return;
    }
    setUploading(true);
    try {
      await uploadDocument(rawFile, values.title, values.doc_type);
      message.success("文档已上传并索引");
      setFileList([]);
      await refresh();
    } catch (error) {
      message.error(error instanceof Error ? error.message : "上传失败");
    } finally {
      setUploading(false);
    }
  }

  return (
    <div className="page-stack">
      <header className="page-heading page-heading-row">
        <div>
          <Typography.Title level={2}>管理后台</Typography.Title>
          <Typography.Text type="secondary">管理知识库、处理工单并查看基础运营指标。</Typography.Text>
        </div>
        <Button icon={<RefreshCw size={16} />} onClick={refresh} loading={loading}>
          刷新
        </Button>
      </header>

      <Row gutter={[16, 16]}>
        <Col xs={24} sm={12} lg={6}>
          <div className="metric-tile">
            <Statistic title="总会话数" value={metrics?.total_conversations ?? 0} />
          </div>
        </Col>
        <Col xs={24} sm={12} lg={6}>
          <div className="metric-tile">
            <Statistic title="总工单数" value={metrics?.total_tickets ?? 0} />
          </div>
        </Col>
        <Col xs={24} sm={12} lg={6}>
          <div className="metric-tile">
            <Statistic title="AI 自动解决率" value={((metrics?.ai_resolve_rate ?? 0) * 100).toFixed(1)} suffix="%" />
          </div>
        </Col>
        <Col xs={24} sm={12} lg={6}>
          <div className="metric-tile">
            <Statistic title="平均响应时间" value={metrics?.avg_latency_ms ?? 0} suffix="ms" />
          </div>
        </Col>
      </Row>

      <Tabs
        className="workspace-tabs"
        items={[
          {
            key: "tickets",
            label: "工单处理",
            children: (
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
                    { title: "分类", dataIndex: "category", width: 100 },
                    { title: "优先级", dataIndex: "priority", width: 100 },
                    {
                      title: "状态",
                      dataIndex: "status",
                      width: 120,
                      render: (value: string) => <Tag color={statusColors[value] ?? "default"}>{value}</Tag>
                    },
                    { title: "更新时间", dataIndex: "updated_at", width: 190 }
                  ]}
                />
              </section>
            )
          },
          {
            key: "documents",
            label: "知识库",
            children: (
              <section className="workspace-panel">
                <Form layout="inline" onFinish={handleUpload} className="upload-form" initialValues={{ doc_type: "faq" }}>
                  <Form.Item name="title" rules={[{ required: true, message: "请输入标题" }]}>
                    <Input placeholder="文档标题" />
                  </Form.Item>
                  <Form.Item name="doc_type">
                    <Select
                      style={{ width: 140 }}
                      options={[
                        { label: "FAQ", value: "faq" },
                        { label: "使用说明", value: "manual" },
                        { label: "保修政策", value: "policy" },
                        { label: "维修指南", value: "repair" }
                      ]}
                    />
                  </Form.Item>
                  <Form.Item>
                    <Upload
                      beforeUpload={() => false}
                      maxCount={1}
                      fileList={fileList}
                      onChange={({ fileList: nextFileList }) => setFileList(nextFileList)}
                    >
                      <Button icon={<UploadCloud size={16} />}>选择文件</Button>
                    </Upload>
                  </Form.Item>
                  <Form.Item>
                    <Button type="primary" htmlType="submit" loading={uploading}>
                      上传并索引
                    </Button>
                  </Form.Item>
                </Form>
                <Table
                  rowKey="id"
                  dataSource={documents}
                  pagination={{ pageSize: 8 }}
                  columns={[
                    { title: "标题", dataIndex: "title" },
                    { title: "文件名", dataIndex: "file_name" },
                    { title: "类型", dataIndex: "doc_type", width: 110 },
                    {
                      title: "状态",
                      dataIndex: "status",
                      width: 110,
                      render: (value: string) => <Tag color={statusColors[value] ?? "default"}>{value}</Tag>
                    },
                    { title: "上传时间", dataIndex: "created_at", width: 190 }
                  ]}
                />
              </section>
            )
          },
          {
            key: "metrics",
            label: "指标口径",
            children: (
              <section className="workspace-panel">
                <Space direction="vertical" size={8}>
                  <Typography.Text>转人工率：工单数 / 总会话数</Typography.Text>
                  <Typography.Text>知识命中率：有检索日志的会话数 / 总会话数</Typography.Text>
                  <Typography.Text>工单解决率：已解决工单数 / 总工单数</Typography.Text>
                  <Typography.Text>AI 自动解决率：用户反馈已解决数 / 总反馈数</Typography.Text>
                </Space>
              </section>
            )
          }
        ]}
      />
    </div>
  );
}

