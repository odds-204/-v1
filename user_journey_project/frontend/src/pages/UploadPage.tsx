import React, { useState } from "react";
import { Button, Card, Space, Typography, Upload, message } from "antd";
import type { UploadProps } from "antd";
import { useNavigate } from "react-router-dom";
import { api } from "../api/client";

export default function UploadPage() {
  const [jobId, setJobId] = useState<string>();
  const navigate = useNavigate();

  const props: UploadProps = {
    name: "file",
    accept: ".csv",
    customRequest: async (options) => {
      const formData = new FormData();
      formData.append("file", options.file as Blob);
      try {
        const res = await api.post("/api/upload", formData, {
          headers: { "Content-Type": "multipart/form-data" }
        });
        setJobId(res.data.job_id);
        message.success("上传成功，分析已完成");
      } catch (err) {
        message.error("上传失败");
      }
    }
  };

  return (
    <Space direction="vertical" style={{ width: "100%" }} size="large">
      <Card>
        <Typography.Title level={3}>用户旅程图分析平台</Typography.Title>
        <Typography.Paragraph>
          上传符合 CSV Schema 的旅程数据文件，系统将执行预处理、统计分析、痛点定位与可视化生成。
        </Typography.Paragraph>
        <Upload {...props} maxCount={1} showUploadList>
          <Button type="primary">上传 CSV 文件</Button>
        </Upload>
      </Card>
      {jobId && (
        <Card>
          <Typography.Text>当前任务 ID：{jobId}</Typography.Text>
          <br />
          <Button style={{ marginTop: 12 }} onClick={() => navigate(`/dashboard?jobId=${jobId}`)}>
            查看仪表板
          </Button>
        </Card>
      )}
    </Space>
  );
}
