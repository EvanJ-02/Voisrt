# -*- mode: python ; coding: utf-8 -*-
import os
import sys
from PyInstaller.utils.hooks import collect_data_files, collect_submodules, collect_all

block_cipher = None

# 获取项目根目录路径
# 使用 os.getcwd() 作为基准，因为我们通常在项目根目录下运行 pyinstaller
PROJECT_DIR = os.getcwd()
print(f"Project Directory: {PROJECT_DIR}")

# 定义数据文件
datas = []

# 添加应用图标（如果存在）
icon_path = os.path.join(PROJECT_DIR, 'icon-square.ico')
if os.path.exists(icon_path):
    print(f"Added application icon: {icon_path}")
else:
    print(f"WARNING: Icon not found at {icon_path}")

# 包含整个 models 目录（保留目录结构），但排除非 CT2 模型、.cache 和 __pycache__
models_src = os.path.join(PROJECT_DIR, 'models')
if os.path.exists(models_src):
    # 遍历 models 目录，只添加需要的子目录
    for item in os.listdir(models_src):
        item_path = os.path.join(models_src, item)
        if os.path.isdir(item_path):
            # 排除 .cache 目录和 __pycache__ 目录
            if item == '.cache' or item == '__pycache__':
                print(f"Skipping system directory: {item}")
                continue
            # 排除所有 turbo 相关模型目录
            if 'turbo' in item.lower():
                print(f"Skipping turbo model directory: {item}")
                continue
            # 仅包含以 -ct2 结尾的模型目录
            if item.endswith('-ct2'):
                print(f"Adding CT2 model directory: {item}")
                datas.append((item_path, os.path.join('models', item)))
            else:
                # 排除原始模型目录和其他目录
                print(f"Skipping redundant model directory: {item}")
                continue
        elif os.path.isfile(item_path):
            # 添加根目录下的文件（如 __init__.py）
            datas.append((item_path, 'models'))
else:
    print(f"WARNING: Models directory not found at {models_src}")

# 包含 faster_whisper 的 assets 数据文件（VAD 模型）
try:
    faster_whisper_data = collect_data_files('faster_whisper')
    datas += faster_whisper_data
    print(f"Added {len(faster_whisper_data)} data files from faster_whisper")
except Exception as e:
    print(f"WARNING: Failed to collect faster_whisper data files: {e}")

# 包含 FFmpeg 可执行文件（放在根目录，即 _internal 同级）
ffmpeg_src = os.path.join(PROJECT_DIR, 'ffmpeg.exe')
ffprobe_src = os.path.join(PROJECT_DIR, 'ffprobe.exe')

if os.path.exists(ffmpeg_src):
    datas.append((ffmpeg_src, '.'))
else:
    print("WARNING: ffmpeg.exe not found in project root")

if os.path.exists(ffprobe_src):
    datas.append((ffprobe_src, '.'))
else:
    print("WARNING: ffprobe.exe not found in project root")

# 如果有默认配置文件，也可以包含
# datas.append(('config.json', '.'))

# 包含 GUI 样式文件
gui_styles_src = os.path.join(PROJECT_DIR, 'src', 'gui', 'styles')
if os.path.exists(gui_styles_src):
    for item in os.listdir(gui_styles_src):
        item_path = os.path.join(gui_styles_src, item)
        if os.path.isfile(item_path) and item.endswith('.qss'):
            datas.append((item_path, os.path.join('src', 'gui', 'styles')))
            print(f"Added GUI style file: {item}")

# 收集 PySide6 的所有组件（二进制文件、数据、隐藏导入）
try:
    pyside6_binaries, pyside6_datas, pyside6_hiddenimports = collect_all('PySide6')
    print(f"Collected PySide6 components: {len(pyside6_binaries)} binaries, {len(pyside6_datas)} datas")
except Exception as e:
    print(f"WARNING: Failed to collect PySide6: {e}")
    pyside6_binaries, pyside6_datas, pyside6_hiddenimports = [], [], []

# 隐藏导入
hiddenimports = [
    # Python standard library modules that may be missing in frozen environment
    'unittest',
    'psutil',  # 添加 psutil 库
    'typing',
    'collections',
    'functools',
    'inspect',
    'faster_whisper',
    'faster_whisper.vad',
    'ctranslate2',
    'av',
    'av.codec',
    'av.filter',
    'av.audio',
    'av.video',
    'PySide6',
    'PySide6.QtCore',
    'PySide6.QtGui',
    'PySide6.QtWidgets',
    'PySide6.QtNetwork',
    'qdarktheme',
    'src',
    'src.core',
    'src.gui',
    'src.utils',
    'src.resources',
]

# 合并 PySide6 的隐藏导入
hiddenimports += pyside6_hiddenimports

# 排除不必要的模块以减小体积
excludes = [
    'tkinter',
    'matplotlib',
    'numpy.random._examples',
    'scipy',
    'pandas',
    'dask',
    'IPython',
    'jupyter',
    'notebook',
    'qtpy',
    'PyQt5',
    'PyQt6',
    'wx',
    'test',
    'torch.distributed',  # 排除 torch.distributed 以避免 hidden import 警告
]

# 分析主脚本
a = Analysis(
    ['src/main.py'],
    pathex=[PROJECT_DIR],  # 添加项目根目录到模块搜索路径
    binaries=pyside6_binaries,  # 添加 PySide6 二进制文件
    datas=datas + pyside6_datas,  # 添加 PySide6 数据文件
    hiddenimports=hiddenimports,
    hookspath=['hooks'],
    hooksconfig={},
    runtime_hooks=['hooks/runtime-torch.py'],
    excludes=excludes,
    noarchive=False,
    optimize=0,
    cipher=block_cipher,
)

# 创建可执行文件
pyz = PYZ(a.pure)

# 创建单个目录的可执行文件
# 控制台模式：默认显示（测试模式），设置为0可隐藏
# 强制隐藏控制台 (Release Mode)
show_console = False 
print(f"Console mode: {'enabled (TEST MODE)' if show_console else 'disabled (RELEASE MODE)'}")

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    name='Voisrt',
    debug=False,
    strip=False,
    upx=False,
    console=show_console,  # 测试模式显示控制台，发布模式隐藏
    icon='icon-square.ico' if os.path.exists('icon-square.ico') else None,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)

# 收集所有文件到目录
coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    upx_exclude=[],
    name='Voisrt',
)
