import { Layout, Menu, Typography, Button, Space, Tag } from "antd";
import { BarChart3, LogOut, MessageSquare, Tickets } from "lucide-react";
import { Link, Outlet, useLocation, useNavigate } from "react-router-dom";
import type { CurrentUser } from "../types";

const { Header, Sider, Content } = Layout;

interface AppLayoutProps {
  user: CurrentUser;
  onLogout: () => void;
}

export default function AppLayout({ user, onLogout }: AppLayoutProps) {
  const location = useLocation();
  const navigate = useNavigate();

  const items = [
    {
      key: "/chat",
      icon: <MessageSquare size={18} />,
      label: <Link to="/chat">智能客服</Link>
    },
    {
      key: "/tickets",
      icon: <Tickets size={18} />,
      label: <Link to="/tickets">我的工单</Link>
    }
  ];

  if (user.role === "admin") {
    items.push({
      key: "/admin",
      icon: <BarChart3 size={18} />,
      label: <Link to="/admin">管理后台</Link>
    });
  }

  const selectedKey = location.pathname.startsWith("/admin")
    ? "/admin"
    : location.pathname.startsWith("/tickets")
      ? "/tickets"
      : "/chat";

  return (
    <Layout className="app-shell">
      <Sider width={232} className="sidebar">
        <div className="brand">
          <div className="brand-mark">AI</div>
          <div>
            <Typography.Text strong>售后协同平台</Typography.Text>
            <Typography.Text type="secondary" className="brand-subtitle">
              扫地机器人
            </Typography.Text>
          </div>
        </div>
        <Menu mode="inline" selectedKeys={[selectedKey]} items={items} className="side-menu" />
      </Sider>
      <Layout>
        <Header className="topbar">
          <Typography.Text type="secondary">当前用户</Typography.Text>
          <Space>
            <Tag color={user.role === "admin" ? "teal" : "blue"}>{user.role}</Tag>
            <Typography.Text strong>{user.username}</Typography.Text>
            <Button
              icon={<LogOut size={16} />}
              onClick={() => {
                onLogout();
                navigate("/login");
              }}
            >
              退出
            </Button>
          </Space>
        </Header>
        <Content className="content">
          <Outlet />
        </Content>
      </Layout>
    </Layout>
  );
}

