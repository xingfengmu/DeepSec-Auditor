# 🛡️ DeepSec AI Auditor (极客网安审计助手)

一款专为网络安全与代码审计打造的 **零切换、纯净沙箱级** AI 悬浮窗工具。
告别繁琐的“截图-打开网页-粘贴”流程，按下快捷键，AI 安全专家瞬间接管。

## ✨ 核心特性

- **🚀 零切换心流**：`Alt + Shift + Q` 一键唤醒原生截图，分析结果以 VS Code 暗黑风格置顶悬浮窗呈现，无需离开 IDE 或终端。
- **👁️ 本地视觉引擎 (去第三方依赖)**：内置 `RapidOCR` 本地离线视觉模块，无需安装 PixPin 等第三方截图软件，直接将原生截图洗为高精度代码纯文本。
- **🧠 深度推演与记忆**：接入 DeepSeek-R1 (Reasoner) 模型，支持打字机流式输出（Streaming）思维链。支持多轮无缝追问与上下文记忆。
- **⌨️ 极客交互**：防键盘误触的完美只读模式、鼠标右键极速复制、`ESC` 键秒级销毁窗口、防并发冲突的 AHK 底层线程锁。

## 🛠️ 安装指南

### 1. 环境准备

- 安装 [AutoHotkey v2](https://www.autohotkey.com/) (必须是 v2.0 及以上版本)
- 安装 Python 3.8+

### 2. 克隆项目与安装依赖

```bash
git clone [https://github.com/Xingfengmu/DeepSec-Auditor.git](https://github.com/Xingfengmu/DeepSec-Auditor.git)
cd DeepSec-Auditor
pip install -r requirements.txt
```
