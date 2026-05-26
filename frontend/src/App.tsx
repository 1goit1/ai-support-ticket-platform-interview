import { Spin, message } from "antd";
import { useEffect, useState } from "react";
import { BrowserRouter, Navigate, Route, Routes, useNavigate } from "react-router-dom";

import { askQuestion, clearToken, getMe, getToken, submitFeedback } from "./api/client";
import AppLayout from "./components/AppLayout";
import AdminDashboard from "./pages/AdminDashboard";
import Chat from "./pages/Chat";
import Login from "./pages/Login";
import MyTickets from "./pages/MyTickets";
import TicketDetail from "./pages/TicketDetail";
import type { ChatResult, CurrentUser } from "./types";


const INITIAL_CHAT_QUESTION = "扫地机器人连不上 Wi-Fi 怎么办？";


function AppRoutes() {
  const [user, setUser] = useState<CurrentUser | null>(null);
  const [booting, setBooting] = useState(true);
  const [question, setQuestion] = useState(INITIAL_CHAT_QUESTION);
  const [result, setResult] = useState<ChatResult | null>(null);
  const [chatLoading, setChatLoading] = useState(false);
  const [feedbackLoading, setFeedbackLoading] = useState(false);
  const navigate = useNavigate();

  function resetChatState() {
    setQuestion(INITIAL_CHAT_QUESTION);
    setResult(null);
    setChatLoading(false);
    setFeedbackLoading(false);
  }

  useEffect(() => {
    if (!getToken()) {
      setBooting(false);
      return;
    }
    getMe()
      .then(setUser)
      .catch(() => {
        clearToken();
        setUser(null);
        resetChatState();
      })
      .finally(() => setBooting(false));
  }, []);

  async function handleAsk() {
    const trimmedQuestion = question.trim();
    if (!trimmedQuestion || chatLoading) {
      return;
    }

    setChatLoading(true);
    try {
      const data = await askQuestion(trimmedQuestion);
      setQuestion(trimmedQuestion);
      setResult(data);
    } catch (error) {
      message.error(error instanceof Error ? error.message : "问答失败");
    } finally {
      setChatLoading(false);
    }
  }

  async function handleFeedback(resolved: boolean) {
    if (!result || feedbackLoading) {
      return;
    }

    setFeedbackLoading(true);
    try {
      const data = await submitFeedback(result.conversation_id, resolved);
      if (data.ticket_id) {
        message.success(`已创建工单 #${data.ticket_id}`);
        setResult((previous) => (previous ? { ...previous, ticket_id: data.ticket_id, need_ticket: true } : previous));
      } else {
        message.success("已记录反馈");
      }
    } catch (error) {
      message.error(error instanceof Error ? error.message : "反馈失败");
    } finally {
      setFeedbackLoading(false);
    }
  }

  if (booting) {
    return (
      <div className="boot-screen">
        <Spin />
      </div>
    );
  }

  if (!user) {
    return (
      <Routes>
        <Route
          path="/login"
          element={
            <Login
              onLogin={(nextUser) => {
                setUser(nextUser);
                resetChatState();
                navigate(nextUser.role === "admin" ? "/admin" : "/chat");
              }}
            />
          }
        />
        <Route path="*" element={<Navigate to="/login" replace />} />
      </Routes>
    );
  }

  return (
    <Routes>
      <Route
        element={
          <AppLayout
            user={user}
            onLogout={() => {
              clearToken();
              setUser(null);
              resetChatState();
            }}
          />
        }
      >
        <Route
          path="/chat"
          element={
            <Chat
              question={question}
              result={result}
              loading={chatLoading}
              feedbackLoading={feedbackLoading}
              onQuestionChange={setQuestion}
              onAsk={handleAsk}
              onFeedback={handleFeedback}
            />
          }
        />
        <Route path="/tickets" element={<MyTickets />} />
        <Route path="/tickets/:id" element={<TicketDetail isAdmin={user.role === "admin"} />} />
        <Route
          path="/admin"
          element={user.role === "admin" ? <AdminDashboard /> : <Navigate to="/chat" replace />}
        />
        <Route path="*" element={<Navigate to={user.role === "admin" ? "/admin" : "/chat"} replace />} />
      </Route>
    </Routes>
  );
}


export default function App() {
  return (
    <BrowserRouter>
      <AppRoutes />
    </BrowserRouter>
  );
}
