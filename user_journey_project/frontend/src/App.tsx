import React from "react";
import { Layout, Menu } from "antd";
import { Link, Route, Routes, useLocation } from "react-router-dom";
import UploadPage from "./pages/UploadPage";
import DashboardPage from "./pages/DashboardPage";
import JourneyDetailPage from "./pages/JourneyDetailPage";
import NetworkPage from "./pages/NetworkPage";

const { Header, Content } = Layout;

export default function App() {
  const location = useLocation();
  const selectedKey =
    location.pathname.startsWith("/dashboard") ? "dashboard" :
    location.pathname.startsWith("/network") ? "network" :
    location.pathname.startsWith("/journey") ? "journey" : "upload";

  return (
    <Layout style={{ minHeight: "100vh" }}>
      <Header>
        <Menu
          theme="dark"
          mode="horizontal"
          selectedKeys={[selectedKey]}
          items={[
            { key: "upload", label: <Link to="/">上传</Link> },
            { key: "dashboard", label: <Link to="/dashboard">仪表板</Link> },
            { key: "network", label: <Link to="/network">网络图</Link> }
          ]}
        />
      </Header>
      <Content style={{ padding: 24 }}>
        <Routes>
          <Route path="/" element={<UploadPage />} />
          <Route path="/dashboard" element={<DashboardPage />} />
          <Route path="/journey/:jobId/:sessionId" element={<JourneyDetailPage />} />
          <Route path="/network" element={<NetworkPage />} />
        </Routes>
      </Content>
    </Layout>
  );
}
