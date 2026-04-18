import React, { useEffect, useMemo, useState } from "react";
import { Card, Col, Empty, Row, Table, Typography } from "antd";
import { useSearchParams, Link } from "react-router-dom";
import Plot from "react-plotly.js";
import { api } from "../api/client";
import OverviewCards from "../components/OverviewCards";

export default function DashboardPage() {
  const [search] = useSearchParams();
  const jobId = search.get("jobId");
  const [overview, setOverview] = useState<any>(null);

  useEffect(() => {
    if (!jobId) return;
    api.get(`/api/batch/overview/${jobId}`).then((res) => setOverview(res.data));
  }, [jobId]);

  const stagePie = useMemo(() => {
    const dist = overview?.segmentation_summary?.stage_distribution || {};
    return {
      data: [{ type: "pie", labels: Object.keys(dist), values: Object.values(dist) }],
      layout: { title: "阶段分布" }
    };
  }, [overview]);

  if (!jobId) return <Empty description="请先上传数据并携带 jobId 进入此页" />;
  if (!overview) return <Typography.Text>加载中...</Typography.Text>;

  return (
    <>
      <OverviewCards
        totalSessions={overview?.meta?.total_sessions}
        nodeCount={overview?.network_summary?.node_count}
        painCount={overview?.pain_points_aggregated?.length}
      />
      <Row gutter={16} style={{ marginTop: 16 }}>
        <Col span={12}>
          <Card title="阶段分布">
            <Plot data={stagePie.data as any} layout={stagePie.layout as any} style={{ width: "100%" }} />
          </Card>
        </Col>
        <Col span={12}>
          <Card title="聚合痛点 Top">
            <Table
              dataSource={overview?.pain_points_aggregated || []}
              rowKey="node"
              pagination={false}
              columns={[
                { title: "节点", dataIndex: "node" },
                { title: "频次", dataIndex: "frequency" },
                { title: "原因", dataIndex: "llm_reason" }
              ]}
            />
          </Card>
        </Col>
      </Row>
      <Card title="旅程样本" style={{ marginTop: 16 }}>
        <Table
          dataSource={overview?.journeys_sample || []}
          rowKey="session_id"
          pagination={{ pageSize: 5 }}
          columns={[
            { title: "Session ID", dataIndex: "session_id" },
            { title: "User ID", dataIndex: "user_id" },
            { title: "事件数", render: (_, row) => row.events?.length || 0 },
            {
              title: "操作",
              render: (_, row) => <Link to={`/journey/${jobId}/${row.session_id}`}>查看详情</Link>
            }
          ]}
        />
      </Card>
    </>
  );
}
