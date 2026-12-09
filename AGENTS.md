# 装配视频 SOP 训练系统 — 项目记忆

本文件是项目的长期记忆。把整个 SOP 文件夹拷贝到另一台电脑后，用 Codex 打开
项目即可自动读取本文件；先读这里，就能掌握背景、进度、约定与下一步，无需
重新解释历史。

## 一、项目定位

一套面向装配场景的“视频 SOP 训练系统”。输入一段装配视频加时间段标注，系统
自动完成特征提取、时序建模、训练与推理，由 PyQt6 桌面端承载“标注 → 提取 →
训练 → 推理 → 报告”全流程。

当前项目由一套“工业视觉检测框架 Demo”改造而来：旧有 9 个检测页面（相机、看板、
流程编辑、硬件、结果查询、MES、日志、参数、人员）仍保留在 `app/pages/`，但已
从导航移除；新的导航为 6 个页面（见“七、关键设计”）。

## 二、运行环境（环境不随项目拷贝）

- 本机解释器：`F:\Python312_package\Scripts\python.exe`（仅本机有效，换机后失效）。
- 依赖清单：`requirements.txt`。
- 阶段 1–4 只需要：PyQt6、PyYAML、opencv-python、numpy、pillow、pyqtgraph。
- 阶段 5 及以后才需要：torch、ultralytics、mediapipe、jinja2（体积大）。

新电脑环境部署步骤：

1. 只拷贝整个项目文件夹，不拷贝 Python 环境。
2. 在目标机新建虚拟环境，执行 `pip install -r requirements.txt`。
3. 阶段 5 之前的开发可只装前几项；torch/ultralytics 需要能访问 PyPI。

## 三、目录结构

```text
SOP/
├─ main.py                 # 入口（训练版 / 完整 6 页面）
├─ license_tool.py         # 授权密钥生成工具
├─ requirements.txt
├─ AGENTS.md               # 本记忆文件
├─ README.md / PROJECT_ARCHITECTURE.md / 打包注释.md
├─ 装配视频SOP训练系统实施方案.pdf   # 双程序与部署方案
├─ app/
│  ├─ main_window.py       # 导航 + 页面组装（NAV_ITEMS）
│  ├─ status_bar.py / theme.py / help_dialog.py / standalone.py
│  ├─ pages/               # 6 个新页面 + 9 个旧页面
│  ├─ services/            # project_service / project_hub / config_service 等
│  ├─ widgets/             # frame_canvas / frame_utils / roi_* / camera_* 等
│  └─ checkdog/            # 授权管理
├─ core/                   # 算法与数据契约（不依赖 PyQt）
│  ├─ schemas.py           # ProjectInfo / VideoItem / Step / VideoAnnotation / NPZ 契约
│  ├─ video.py             # VideoReader（OpenCV 解码取帧）
│  └─ annotation.py        # 标注校验 / 时间段展开 / class_map
├─ configs/default.yaml    # 全局配置
├─ config/  flow/          # 旧检测框架的配置与模板（保留，未接入新流程）
├─ assets/mediapipe/       # MediaPipe 模型 .task（已从 models/ 迁移至此）
├─ models/                 # 已空，预留给 SOPNet(PyTorch) 代码
├─ data/                   # 运行期数据（videos/annotations/features/projects_index.json，不入库）
├─ weights/  reports/      # 权重与报告（不入库）
├─ drivers/  algorithms/   # 预留硬件驱动与检测算法（未接入）
├─ cam_hand/               # 独立手势识别子项目（MediaPipe/OpenCV 双后端）
├─ ui/  oriui/             # Qt Designer .ui 文件
├─ log/  修改/             # 日志与历史需求记录
└─ checknum/               # 空目录，用途待定
```

## 四、数据契约

全部在 `core/schemas.py`：

- `ProjectInfo`：项目名/版本/根目录/步骤类别表/零件类别表/视频列表。持久化为
  `<项目目录>/project.json`。
- `VideoItem`：视频记录，含 `path`（相对 root_dir）与 `step`（所属步骤类别，空为未分类）。
  `from_dict` 兼容旧版纯字符串格式。
- `Step`：一个步骤的时间段（id/name/start/end，秒）。
- `VideoAnnotation`：一段视频的标注，含 fps/frame_count/resolution/steps/class_map，
  持久化为 `data/annotations/<视频名>.json`。
- `FEATURE_NPZ_SCHEMA`：特征 NPZ 布局（feat/labels/frame_idx）。

运行期项目索引 `data/projects_index.json` 记录已建项目 root_dir，用于项目下拉。
该文件是运行期数据、不入库；自动化测试请勿污染它（见“已知注意事项”）。

## 五、模型选型（已定，勿改）

- 识别（检测）：YOLOv26（零件检测 YOLOv26-n/s/m，姿态 YOLOv26-pose）。
- 手势识别：MediaPipe Hands（左右手 21 关键点）。
- 时序模型：SOPNet，PyTorch BiLSTM + Attention。
- 曲线可视化：pyqtgraph。
- 报告导出：jinja2（HTML → PDF）。

## 六、当前进度

已完成：

- 阶段 0：分支 `refactor/sop-trainer`、`.gitignore`、解释器锁定。
- 界面骨架：6 个新页面接入导航。
- 阶段 1：目录与数据契约（core/configs/data/weights/reports/assets、.task 迁移、schemas）。
- 阶段 2：项目管理页（ProjectService + 新建/打开/保存/类别表/视频导入/自动落盘）。
- 阶段 3：视频标注页（VideoReader + 播放/时间轴/起止标注/JSON 保存/重载）。
- 阶段 4：零件标注页（抽帧 + 拖拽画框 + YOLO 标签导出 + 模拟预标注）。
- 跨页联动：project_hub 共享当前项目；项目下拉扫描/切换；视频导入步骤分类。

未完成（后续阶段）：

- 阶段 5：特征提取页（需先装 torch/ultralytics/mediapipe，接 YOLOv26 + MediaPipe + 拼特征写 NPZ）。
- 阶段 6：训练页（SOPNet 定义与训练、pyqtgraph 曲线、权重保存）。
- 阶段 7：推理/预测页（滑窗推理 + 后处理 + 偏差检测 + 报告导出）。
- 阶段 8：收尾（归档旧页面、重写文档、单元测试、端到端验收）。
- 阶段 9：双程序拆分与部署（推理版入口、双依赖清单、打包、绿色部署验证）。

## 七、关键设计与约定

- 新导航 6 页：项目管理、视频标注、零件标注、特征提取、训练、推理/预测；
  旧 9 页保留在 `app/pages/` 但不在 `NAV_ITEMS`，阶段 8 再归档或删除。
- `app/services/project_hub.py` 的 `project_hub` 是跨页当前项目单例：项目管理页
  创建/切换/保存后 `set_project()`，视频标注页、零件标注页订阅 `project_changed` 刷新。
- 项目管理页类别表“增删改即自动落盘”，无需手动保存；导入视频时可选步骤类别。
- 全程相对路径，禁止写死盘符；旧配置里的绝对路径（如 `E:/codex_pj/SOP`）部署前要清理。
- `data/`、`weights/`、`reports/`、`*.pt/.pth/.onnx/.task/.npz` 已在 `.gitignore`。
- 授权 `app/checkdog` 基于机器码绑定（系统名+主机名+MAC），换机需重新激活。
- 硬性要求：**所有新代码必须写详细注释 + 模块级“使用方法”说明 + 关键“插入点”注释**。

## 八、入口与调试

- 完整启动：`python main.py`。
- 单页调试：`python app/pages/<页面>.py`（每个页面末尾都有 standalone 入口）。
- 无界面验证：设 `QT_QPA_PLATFORM=offscreen` 后实例化 `MainWindow` 或各页面。

## 九、部署方案（双程序）

目标是把“训练”与“推理”拆成两套程序，交付一个顶层项目文件夹，只拷贝项目、
环境分别部署：

- 训练版（服务器）：完整 6 页面，入口 `main.py`，依赖 `requirements_train.txt`。
- 推理版（边缘设备）：只开推理/预测页，入口 `main_infer.py`，依赖 `requirements_runtime.txt`。
- 模型/权重放 `assets/mediapipe/` 与 `weights/`，配置放 `configs/`，全程相对路径。

详细内容见根目录的《装配视频SOP训练系统实施方案.pdf》。

## 十、已知注意事项 / 坑

- opencv 是 5.0 系列（5.0.0.93），接入新功能时注意 API 兼容。
- MediaPipe 模型 `.task` 已从 `models/` 迁到 `assets/mediapipe/`；`models/` 留给 SOPNet 代码。
- `data/projects_index.json` 是运行期数据；做自动化测试时把 `ProjectService.index_path`
  指向临时文件，避免污染真实索引（曾因此导致启动 PermissionError）。
- 授权签名密钥硬编码在 `app/checkdog/license_manager.py`（Demo 可接受，商用要改）。
- `checknum/` 为空目录，用途待定。

## 十一、下一步

按阶段顺序推进：阶段 5 → 6 → 7 → 8 → 9。阶段 5 是当前阻塞点，需要在新电脑上
放行网络安装 torch / ultralytics / mediapipe 后才能继续。
