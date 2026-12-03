# 焰途智引 · 智能火灾应急指挥系统

基于 **YOLOv5 视觉识别 + 物联网传感器 + 串口通信** 的楼宇火灾应急指挥平台。系统将摄像头火焰/烟雾检测、温湿度烟雾传感数据、楼层平面图与应急语音播报整合到一个 Web 大屏中，用于火灾发生时的实时态势感知与处置引导。

## 界面预览

### 数据可视化监控大屏

![数据可视化监控大屏](docs/screenshots/dashboard.png)

### 视频监控与传感数据

![视频监控与温湿度烟雾监测](docs/screenshots/monitor.png)

### 火灾安全分析与逃生规划

![建筑平面图与火灾安全分析](docs/screenshots/safety-analysis.png)

## 功能特性

- **视觉火情识别**：YOLOv5 自定义权重检测画面中的火焰与烟雾，支持实时视频流分析与历史图片复检
- **多传感器监测**：通过串口（默认 `COM3 @ 115200`）采集各房间温度、湿度、烟雾浓度，写入 SQLite
- **三维态势大屏**：按楼层/房间展示传感数据热力状态与告警等级
- **楼层截面图**：内置楼层平面图，直观定位起火点与疏散路径
- **应急语音播报**：检测到火情后通过串口向现场设备下发语音脚本
- **Web 管理端**：登录、传感器数据管理、SQL 控制台、检测结果统计
- **天气联动**：调用外部天气接口辅助研判

## 技术栈

| 层 | 技术 |
| --- | --- |
| Web 框架 | Flask 3 + Jinja2 |
| 视觉检测 | PyTorch + YOLOv5（`weights/best.pt`） |
| 图像处理 | OpenCV、Pillow、NumPy |
| 数据存储 | SQLite（`static/database/sensor_data.db`） |
| 硬件通信 | pyserial（串口传感器 / 语音模块） |
| 前端 | HTML + CSS + 原生 JS + ECharts |

## 目录结构

```text
焰途智引/
├── app.py                    # Flask 主程序（大屏、识别、传感器、天气等路由）
├── camera.py                 # 摄像头采集与 YOLOv5 推理
├── serial_service.py         # 串口传感器数据采集服务
├── config.py                 # 应用配置（SECRET_KEY 由环境变量注入）
├── yolov5_config.json        # 检测参数（权重、阈值、设备）
├── data.py / yolov5.py       # 数据与模型辅助
├── models/                   # YOLOv5 模型定义
├── utils/                    # YOLOv5 通用工具
├── weights/
│   └── best.pt               # 训练好的火焰/烟雾检测权重（约 70MB）
├── templates/                # 页面模板（大屏、识别、传感器、SQL 控制台、登录）
├── static/
│   ├── database/sensor_data.db   # 演示用传感器数据库
│   ├── images/  picture/  video/ # 界面素材与演示视频
│   ├── 楼层截面图/               # 楼层平面图
│   ├── css/  js/  audio/  font/
│   └── recorder.js
├── requirements.txt
└── LICENSE
```

## 快速开始

```bash
# 1. 安装依赖（建议 Python 3.10+，虚拟环境）
python -m venv .venv
.venv\Scripts\activate          # Windows
pip install -r requirements.txt

# 2. 设置会话密钥（可选，未设置时使用开发默认值）
set SECRET_KEY=your-random-secret   # Windows CMD
$env:SECRET_KEY="your-random-secret" # PowerShell

# 3. 启动
python app.py
```

访问 <http://127.0.0.1:5000>。

### 演示账号

- 用户名 / 密码：`admin` / `admin`
- 该账号存于演示数据库 `static/database/sensor_data.db` 的 `users` 表，**生产部署请务必修改**。

## 硬件与配置说明

- **串口**：`serial_service.py` 默认 `PORT = "COM3"`、`BAUDRATE = 115200`，按实际设备修改；`app.py` 中语音下发端口默认为 `COM4`。
- **摄像头**：`camera.py` 支持本地摄像头或 RTSP 流，修改其中视频源地址即可。
- **检测参数**：`yolov5_config.json` 中的 `weights`、`conf_thres`、`device`（`cpu`/`cuda:0`）可调。
- **模型权重**：仓库已附带 `weights/best.pt`（约 70MB）。如需替换为自行训练的权重，同名覆盖即可。

## 说明

- 本仓库为毕业设计项目，演示数据库中的账号、房间与传感数据均为示例数据，非真实设施数据。
- 若用于实际场景，请更换所有默认凭据、启用 HTTPS，并遵循当地消防与数据安全法规。

## License

[MIT](./LICENSE)
