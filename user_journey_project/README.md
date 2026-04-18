# 用户旅程图数据分析方法研究

这是一个按项目方案实现的完整工程骨架，包含：

- 通用原始用户旅程 CSV Schema
- Python 数据处理标准库 `userjourney`
- FastAPI 后端接口
- React + TypeScript 前端
- 三类合成测试数据（电商、SaaS、教育）
- Plotly 单旅程可视化扩展

## 项目结构

```text
backend/              FastAPI 后端
frontend/             React 前端
libs/userjourney/     Python 分析标准库
data/synthetic/       合成 CSV 数据
scripts/              运行与数据生成脚本
```

## 已实现内容

- 预处理模块：加载、校验、修复、填充、衍生特征、会话重构、异常会话过滤
- 统计分析：阶段分割、节点分裂/合并、聚类、网络分析
- ML/LLM 增强分析：规则痛点定位、可插拔 LLM 归因接口、默认启发式 fallback
- 后处理：统一输出前端友好的 JSON 结构
- Plotly：`UserJourneyPlot` 类，可生成时间线、阶段带、痛点标记、情绪曲线
- FastAPI 接口：上传、状态、单旅程、Plotly JSON、批量总览、网络、聚类
- React 页面：上传页、仪表板、旅程详情、网络图页
- 合成数据：电商、SaaS、教育各 150 条会话

## 无法直接打包的部分

以下部分按方案做成“可插拔接口”，但未内置外部资源：

1. **本地大语言模型权重**
   - 方案中提到 Qwen2.5-1.5B 一类本地模型。
   - 本项目已实现统一 `LLMAnalyzer` 接口与启发式 fallback。
   - 若要启用真实模型，需要你自行安装本地推理服务或提供兼容 API。

2. **Docker 与 GitHub 发布**
   - 你的最新方案说明中“部署与版本控制部分暂不展开”，因此本交付未包含 Dockerfile 与 CI 配置。
   - 如需，我可以后续继续补齐。

## 快速启动

### 后端

```bash
cd backend
python -m venv .venv
source .venv/bin/activate  # Windows 使用 .venv\Scripts\activate
pip install -r requirements.txt
uvicorn app.main:app --reload
```

### 前端

```bash
cd frontend
npm install
npm run dev
```

### 合成数据重生成

```bash
python scripts/generate_synthetic_data.py
```

## 默认前端接口地址

- 后端：`http://localhost:8000`
- 前端：`http://localhost:5173`
