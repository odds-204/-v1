import React, { useEffect, useMemo, useState } from "react";
import { Card, Empty, Table, Typography } from "antd";
import Plot from "react-plotly.js";
import { useSearchParams } from "react-router-dom";
import { api } from "../api/client";

export default function NetworkPage() {
  const [search] = useSearchParams();
  const jobId = search.get("jobId");
  const [payload, setPayload] = useState<any>(null);

  useEffect(() => {
    if (!jobId) return;
    api.get(`/api/batch/network/${jobId}`).then((res) => setPayload(res.data));
  }, [jobId]);

  const stageBar = useMemo(() => {
    const edges = payload?.payload?.stage_edges || [];
    return {
      data: [{
        type: "bar",
        x: edges.map((e: any) => `${e.stage}→${e.next_stage}`),
        y: edges.map((e: any) => e.weight)
      }],
      layout: { title: "阶段转移频次" }
    };
  }, [payload]);

  if (!jobId) return <Empty description="请在 URL 上带 ?jobId=..." />;
  if (!payload) return <Typography.Text>加载中...</Typography.Text>;

  return (
    <>
      <Card title="阶段转移图（简版）">
        <Plot data={stageBar.data as any} layout={stageBar.layout as any} style={{ width: "100%" }} />
      </Card>
      <Card title="瓶颈节点" style={{ marginTop: 16 }}>
        <Table
          dataSource={payload?.metrics?.bottleneck_nodes || []}
          rowKey="node"
          pagination={false}
          columns={[
            { title: "节点", dataIndex: "node" },
            { title: "PageRank", dataIndex: "pagerank" },
            { title: "介数", dataIndex: "betweenness" }
          ]}
        />
      </Card>
    </>
  );
}
