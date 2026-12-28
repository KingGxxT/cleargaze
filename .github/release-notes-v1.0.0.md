## 清眸 ClearGaze v1.0.0 · Windows 单文件版

**ClearGaze.exe（约 23.4 MB）**：双击即可运行，无需安装 Python 或 PySide6。

### 功能

- **防蓝光 0–100% 调节**：三档预设（20 / 35 / 50%）、按时段自动调节、全屏暖色遮罩（点击穿透、不抢焦点）
- **三档提醒**：远眺（默认 20 分钟 / 20 秒）、休息（40 分钟 / 5 分钟）、起身活动（30 分钟 / 2 分钟）；可调可停，带全屏休息引导
- **本地数据**：只写 `%APPDATA%\ClearGaze\`，不联网、无账号
- **轻量**：单文件 23.4 MB；启动只创建总览页（其余 4 页首访才创建），并定期归还工作集页，任务管理器「内存」约 14–17 MB

### 构建与校验

- 由 GitHub Actions 在 `windows-latest` 上按仓库内 `ClearGaze.spec` 构建（与本地 `python -m PyInstaller --noconfirm --distpath dist ClearGaze.spec` 同一份源码与配置）
- 工作流内含冒烟：启动 `ClearGaze.exe --demo`，确认主窗口存活后退出
- 仓库测试 35/35 通过；5 页面 × 5 尺寸共 30 组布局断言 0 违规

### 说明

- **未签名**：Windows SmartScreen 可能提示「未知发布者」，选择「更多信息 → 仍要运行」即可
- 健康习惯辅助工具，**不是医疗器械**，不构成医疗建议
