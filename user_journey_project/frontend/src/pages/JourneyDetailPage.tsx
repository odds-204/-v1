import React, { useEffect, useState } from "react";
import { Card, Col, Empty, Row, Table, Typography } from "antd";
import Plot from "react-plotly.js";
import { useParams } from "react-router-dom";
import { api } from "../api/client";

export default function JourneyDetailPage() {
  const { jobId, sessionId } = useParams();
  const [journey, setJourney] = useState<any>(null);
  const [plot, setPlot] = useState<any>(null);

  useEffect(() => {
    if (!jobId || !sessionId) return;
    api.get(`/api/journey/${jobId}/${sessionId}`).then((res) => setJourney(res.data));
    api.get(`/api/journey/${jobId}/${sessionId}/plot`).then((res) => setPlot(res.data));
  }, [jobId, sessionId]);

  if (!jobId || !sessionId) return <Empty />;
  if (!journey || !plot) return <Typography.Text>加载中...</Typography.Text>;

  return (
    <Row gutter={16}>
      <Col span={16}>
        <Card title={`旅程 ${sessionId}`}>
          <Plot data={plot.data as any} layout={plot.layout as any} style={{ width: "100%" }} />
        </Card>
      </Col>
      <Col span={8}>
        <Card title="痛点事件">
          <Table
            dataSource={(journey.events || []).filter((e: any) => e.is_pain_point)}
            rowKey="event_index"
            pagination={false}
            columns={[
              { title: "序号", dataIndex: "event_index" },
              { title: "动作", dataIndex: "action_type" },
              { title: "页面", dataIndex: "screen_name" },
              { title: "原因", dataIndex: "llm_reason" }
            ]}
          />
        </Card>
      </Col>
    </Row>
  );
}
