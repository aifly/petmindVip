# PetGuard AI - 智能宠物健康审核系统

## 项目简介

PetGuard AI 是一款基于人工智能的宠物健康审核系统，通过上传宠物照片，利用智谱 AI 大模型进行智能分析，帮助宠物主人快速了解宠物的健康状况，提供专业的健康建议和预警。

## 技术栈

| 层级 | 技术 |
|------|------|
| 前端 | Next.js 14、React 18、Tailwind CSS、TypeScript |
| 后端 | Python 3.11、FastAPI、Uvicorn |
| AI 模型 | 智谱 AI（GLM-4V 多模态大模型） |
| 向量数据库 | ChromaDB |
| 容器化 | Docker、Docker Compose |

## 项目结构

```
petguard-ai/
├── backend/                # 后端服务
│   ├── Dockerfile          # 后端 Docker 镜像配置
│   ├── main.py             # FastAPI 应用入口
│   ├── requirements.txt    # Python 依赖
│   └── data/               # 数据持久化目录
│       └── chroma_db/      # ChromaDB 向量数据库存储
├── frontend/               # 前端服务
│   ├── Dockerfile          # 前端 Docker 镜像配置
│   ├── package.json        # Node.js 依赖
│   ├── next.config.js      # Next.js 配置
│   ├── public/             # 静态资源
│   └── src/                # 源代码
│       ├── app/            # App Router 页面
│       └── components/     # React 组件
├── docker-compose.yml      # Docker Compose 编排配置
├── .env.example            # 环境变量示例
├── .gitignore              # Git 忽略规则
└── README.md               # 项目说明文档
```

## 快速开始（本地开发）

### 环境要求

- Python 3.11+
- Node.js 20+
- 智谱 AI API Key（[申请地址](https://open.bigmodel.cn/)）

### 1. 克隆项目

```bash
git clone https://github.com/your-repo/petguard-ai.git
cd petguard-ai
```

### 2. 配置环境变量

```bash
cp .env.example .env
# 编辑 .env 文件，填入你的智谱 API Key
```

### 3. 启动后端

```bash
cd backend
pip install -r requirements.txt
python main.py
```

后端服务将在 `http://localhost:8000` 启动。

### 4. 启动前端

```bash
cd frontend
npm install
npm run dev
```

前端服务将在 `http://localhost:3000` 启动。

### 5. 访问应用

打开浏览器访问 `http://localhost:3000`，即可使用 PetGuard AI。

## Docker 部署

### 环境要求

- Docker 20.10+
- Docker Compose 2.0+

### 一键部署

```bash
# 1. 克隆项目并进入目录
git clone https://github.com/your-repo/petguard-ai.git
cd petguard-ai

# 2. 配置环境变量
cp .env.example .env
# 编辑 .env 文件，填入你的智谱 API Key

# 3. 构建并启动服务
docker compose up -d --build

# 4. 查看服务状态
docker compose ps

# 5. 查看日志
docker compose logs -f
```

### 服务地址

| 服务 | 地址 |
|------|------|
| 前端应用 | http://localhost:3000 |
| 后端 API | http://localhost:8000 |
| API 文档 | http://localhost:8000/docs |

### 停止服务

```bash
docker compose down
```

### 停止服务并清除数据卷

```bash
docker compose down -v
```

## API 文档

### POST /api/audit - 上传图片进行健康审核

上传宠物照片，AI 将分析宠物的健康状况并返回审核报告。

**请求方式：** `POST`

**请求路径：** `/api/audit`

**Content-Type：** `multipart/form-data`

**请求参数：**

| 参数名 | 类型 | 必填 | 说明 |
|--------|------|------|------|
| file | File | 是 | 宠物图片文件（支持 JPG、PNG、WEBP） |

**响应示例：**

```json
{
  "code": 200,
  "message": "审核完成",
  "data": {
    "health_status": "healthy",
    "analysis": "该宠物外观状态良好，毛发有光泽，眼睛明亮...",
    "suggestions": ["建议定期驱虫", "保持充足饮水"],
    "risk_level": "low"
  }
}
```

### GET /api/health - 健康检查

检查后端服务是否正常运行。

**请求方式：** `GET`

**请求路径：** `/api/health`

**响应示例：**

```json
{
  "status": "ok",
  "version": "1.0.0"
}
```

## 系统架构

```
┌─────────────────────────────────────────────────┐
│                   用户浏览器                      │
│              http://localhost:3000               │
└────────────────────┬────────────────────────────┘
                     │
                     ▼
┌─────────────────────────────────────────────────┐
│              前端 (Next.js)                      │
│  ┌──────────┐  ┌──────────┐  ┌──────────────┐  │
│  │ 图片上传  │  │ 审核结果  │  │ 历史记录     │  │
│  │  组件    │  │  展示    │  │  查询        │  │
│  └────┬─────┘  └────▲─────┘  └──────┬───────┘  │
│       │              │               │          │
│       └──────────────┴───────────────┘          │
│                      │ HTTP API                  │
└──────────────────────┼──────────────────────────┘
                       │
                       ▼
┌─────────────────────────────────────────────────┐
│              后端 (FastAPI)                      │
│  ┌──────────┐  ┌──────────┐  ┌──────────────┐  │
│  │ 图片接收  │  │ AI 审核  │  │ 结果存储     │  │
│  │  处理    │  │  调用    │  │ ChromaDB     │  │
│  └────┬─────┘  └────▲─────┘  └──────────────┘  │
│       │              │                          │
└───────┼──────────────┼──────────────────────────┘
        │              │
        │              ▼
        │   ┌─────────────────────┐
        │   │   智谱 AI (GLM-4V)  │
        │   │   多模态大模型       │
        │   └─────────────────────┘
        │
        ▼
┌─────────────────────┐
│   数据持久化         │
│   ./backend/data/   │
└─────────────────────┘
```

## 阶段完成清单

### 第一阶段：基础框架搭建
- [x] 项目初始化与目录结构
- [x] 后端 FastAPI 基础框架
- [x] 前端 Next.js 基础框架
- [x] Docker 容器化配置
- [x] Docker Compose 编排
- [x] 环境变量管理

### 第二阶段：核心功能开发
- [ ] 图片上传与预处理
- [ ] 智谱 AI 多模态接口对接
- [ ] 宠物健康审核逻辑
- [ ] 审核结果展示页面
- [ ] ChromaDB 向量存储集成

### 第三阶段：功能完善
- [ ] 审核历史记录
- [ ] 用户反馈与评分
- [ ] 健康报告导出（PDF）
- [ ] 多宠物管理

### 第四阶段：优化与部署
- [ ] 性能优化与缓存策略
- [ ] 单元测试与集成测试
- [ ] CI/CD 流水线配置
- [ ] 生产环境部署
- [ ] 监控与日志告警

## 许可证

MIT License

## 贡献指南

欢迎提交 Issue 和 Pull Request 来参与项目贡献。在提交 PR 之前，请确保代码通过所有测试。
