import React from "react";
import { Card, Col, Row, Statistic } from "antd";

interface Props {
  totalSessions?: number;
  nodeCount?: number;
  painCount?: number;
}

export default function OverviewCards({ totalSessions, nodeCount, painCount }: Props) {
  return (
    <Row gutter={16}>
      <Col span={8}><Card><Statistic title="会话数" value={totalSessions ?? 0} /></Card></Col>
      <Col span={8}><Card><Statistic title="节点数" value={nodeCount ?? 0} /></Card></Col>
      <Col span={8}><Card><Statistic title="聚合痛点数" value={painCount ?? 0} /></Card></Col>
    </Row>
  );
}
