# Voisrt

本地智能字幕生成工具 | Local Video Subtitle Generator

<p align="center">
  <img src="icon-square.ico" width="128" height="128" alt="Voisrt Logo">
</p>

<p align="center">
  <a href="https://github.com/yourusername/voisrt/releases">
    <img src="https://img.shields.io/github/v/release/yourusername/voisrt?include_prereleases&label=latest" alt="Latest Release">
  </a>
  <img src="https://img.shields.io/badge/platform-Windows%20x64-blue" alt="Platform">
  <img src="https://img.shields.io/badge/Python-3.10%2B-blue" alt="Python">
</p>

---

## 📖 简介

Voisrt 是一款基于 **faster-whisper** 的本地语音识别与字幕生成工具，完全**离线运行**，无需额外下载或通过API调用模型来进行视频的srt识别。
考虑部分电脑配置较低，最终没有选用faster-whisper的large-v3模型，仅使用medium模型+base模型。
适用于需要为视频添加字幕的内容创作者、视频剪辑爱好者、字幕组工作人员，以及注重数据隐私的矫情党。

## ✨ 核心功能

- 🎬 **视频转字幕**：选择 MP4 视频，自动生成 SRT 字幕文件
- 🌐 **强制英译**：一键生成英文字幕，便于国际化传播
- 📝 **双语输出**：可选输出原语言字幕 + 英文字幕
- 📄 **TXT 导出**：同步导出纯文本格式
- 🎯 **智能检测**：自动检测视频语言
- 🔒 **完全离线**：本地处理，无需网络连接
- ⚙️ **模型选择**：支持多种 Whisper 模型
- 🎨 **现代界面**：简洁直观的图形界面

## 🛠️ 技术栈

| 组件 | 技术 |
|------|------|
| 核心引擎 | faster-whisper (CTranslate2) |
| 模型 | whisper-medium (CT2 优化) |
| GUI | PySide6 |
| 音频处理 | FFmpeg (内置) |
| 打包 | PyInstaller + Inno Setup |

## 📥 自动策略表
| 环境                       | 模型     | 精度           | 设备   |
| ------------------------ | ------ | ------------ | ---- |
| GPU ≥8GB                 | medium | float16      | cuda |
| GPU 5~8GB                | medium | int8_float16 | cuda |
| GPU 3~5GB                | medium | int8_float16 | cuda |
| GPU <3GB                 | base   | int8_float16 | cuda |
| CPU + AVX2 + ≥16GB + ≥8核 | medium | int8         | cpu  |
| CPU + AVX2 + ≥12GB       | base   | int8         | cpu  |
| CPU 无 AVX2               | base   | int8         | cpu  |

## 📖 使用方法

1. 启动 Voisrt
2. 点击 **"添加文件"** 选择 MP4 视频（支持多选）
3. 根据需要勾选输出选项：
   - ☑️ 输出原语言字幕
   - ☑️ 导出 TXT 纯文本
4. 选择模型和语言（默认自动检测）
5. 点击 **"开始处理"**
6. 字幕文件将保存到输出目录

### 输出文件说明

| 文件类型 | 命名规则 | 说明 |
|----------|----------|------|
| 原语言字幕 | `视频名_zh.srt` | 中文 |
| 英文字幕 | `视频名_en.srt` | 强制翻译 |
| 纯文本 | `视频名.txt` | 无时间戳 |

## 📁 项目结构

```
Voisrt/
├── src/                    # 源代码
│   ├── main.py            # 入口点
│   ├── gui/               # 图形界面
│   ├── core/              # 核心业务逻辑
│   └── utils/             # 工具模块
├── models/                # AI 模型（运行时加载）
├── tests/                 # 测试文件
├── voisrt.spec           # PyInstaller 配置
├── setup.iss             # Inno Setup 配置
└── requirements.txt      # Python 依赖
```

## 🔧 开发相关

### 本地开发

```powershell
# 1. 克隆仓库
git clone https://github.com/EvanJ-02/voisrt.git
cd voisrt

# 2. 创建虚拟环境
python -m venv venv
.\venv\Scripts\Activate.ps1

# 3. 安装依赖
pip install -r requirements.txt

# 4. 运行
python src/main.py
```

### 打包

```powershell
# PyInstaller 打包
.\venv\Scripts\python.exe -m PyInstaller voisrt.spec --clean --noconfirm

# 生成安装包（需安装 Inno Setup）
& "C:\Program Files (x86)\Inno Setup 6\ISCC.exe" setup.iss
```

## 📝 版本历史

- **V2.4.4** (2026-02-22): 模型更换为 medium，优化语言选择，修复控制台闪烁
- **V2.4.3** (2026-02-21): 启动速度优化，硬件检测弹窗
- 查看完整日志：[项目进展日志.md](./项目进展日志.md)

## 📄 许可证

MIT License

## 👤 作者

- 作者：EvanJ-02
- GitHub：https://github.com/EvanJ-02/voisrt

---

*完全离线 · 简单高效 · 保护隐私*
