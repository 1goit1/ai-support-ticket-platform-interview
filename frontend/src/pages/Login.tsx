import { Button, Form, Input, Typography, message } from "antd";
import { Lock, UserRound } from "lucide-react";
import { useState } from "react";
import { login, setToken } from "../api/client";
import type { CurrentUser } from "../types";

interface LoginProps {
  onLogin: (user: CurrentUser) => void;
}

export default function Login({ onLogin }: LoginProps) {
  const [loading, setLoading] = useState(false);

  async function handleFinish(values: { username: string; password: string }) {
    setLoading(true);
    try {
      const result = await login(values.username, values.password);
      setToken(result.access_token);
      onLogin({ id: 0, username: result.username, role: result.role as CurrentUser["role"] });
      message.success("登录成功");
    } catch (error) {
      message.error(error instanceof Error ? error.message : "登录失败");
    } finally {
      setLoading(false);
    }
  }

  return (
    <main className="login-screen">
      <section className="login-panel">
        <div className="login-copy">
          <Typography.Title level={1}>扫地机器人售后协同平台</Typography.Title>
          <Typography.Paragraph>
            面向售后问题处理的轻量 AI 应用：知识库问答、工单流转和基础指标统计。
          </Typography.Paragraph>
          <div className="demo-accounts">
            <span>普通用户：user / user123</span>
            <span>管理员：admin / admin123</span>
          </div>
        </div>
        <Form layout="vertical" className="login-form" onFinish={handleFinish} initialValues={{ username: "user" }}>
          <Typography.Title level={3}>登录</Typography.Title>
          <Form.Item name="username" label="用户名" rules={[{ required: true, message: "请输入用户名" }]}>
            <Input prefix={<UserRound size={16} />} placeholder="user" />
          </Form.Item>
          <Form.Item name="password" label="密码" rules={[{ required: true, message: "请输入密码" }]}>
            <Input.Password prefix={<Lock size={16} />} placeholder="user123" />
          </Form.Item>
          <Button type="primary" htmlType="submit" loading={loading} block>
            登录系统
          </Button>
        </Form>
      </section>
    </main>
  );
}

