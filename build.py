'''
Author: NirvIucE 1750682685@qq.com
Date: 2026-07-03 22:08:43
LastEditors: NirvIucE 1750682685@qq.com
LastEditTime: 2026-07-04 17:40:48
FilePath: \my-free_down_video\build.py
Description: 这是默认设置,请设置`customMade`, 打开koroFileHeader查看配置 进行设置: https://github.com/OBKoro1/koro1FileHeader/wiki/%E9%85%8D%E7%BD%AE
'''
"""
一键打包脚本
用法: python build.py
输出: dist/bilibili-downloader/ 目录，压缩即可分发
"""

import json
import os
import shutil
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent #即my-free_down_video/
DIST = ROOT / "dist" / "bilibili-downloader"

def run(cmd, cwd = None):
    """执行命令，失败就报错"""
    print(f" > {cmd}")
    subprocess.run(cmd, shell=True, cwd=cwd, check=True)

def clean():
    """清空上次打包"""
    if DIST.exists():
        shutil.rmtree(DIST)
    DIST.mkdir(parents=True)
    print("[1/7] 清空目标目录")

def copy_backend():
    """复制后端源码（排除不必要文件）"""
    src = ROOT / "backend" / "app"
    dst = DIST / "src" / "app"
    shutil.copytree(
        src,
        dst,
        ignore = shutil.ignore_patterns("__pycache__", "*.pyc")
    )
    print("[2/7] 复制后端源码 -> dist/src/app")
    

def copy_python():
    """复制嵌入式 Python 运行时，并启用 site-packages 支持"""
    embed = ROOT / "python_embed"
    if not (embed / "python.exe").exists():
        raise FileNotFoundError(
            "请下载嵌入式 Python 解压到 python_embed/\n"
            "  https://www.python.org/downloads/windows/"
        )
    shutil.copytree(embed, DIST / "python", dirs_exist_ok=True)

    # 配置 Embedded Python 加载我们的依赖包
    # Embedded Python 通过 ._pth 文件控制 sys.path（不用 import site）
    # 添加 ../Lib/site-packages 让 Python 能找到 fastapi、yt-dlp 等
    for f in (DIST / "python").glob("*._pth"):
        content = f.read_text()
        if "../Lib/site-packages" not in content:
            # 移除可能存在的 import site（会污染用户系统环境）
            content = content.replace("import site", "")
            # 移除残留的注释
            content = content.replace("#import site", "")
            # 追加我们自己的 site-packages 路径
            content = content.rstrip() + "\n../Lib/site-packages\n"
            f.write_text(content)
            print(f"    [OK] 已配置 site-packages ({f.name})")
            break

    print("[3/7] 复制 Python Embedded → dist/python/")


def install_deps():
    """把 pip 依赖硬拷贝到分发包中"""
    site_packages = DIST / "Lib" / "site-packages"
    site_packages.mkdir(parents=True)

    # 方法：用系统 pip 安装依赖到 --target 目录
    req = ROOT / "backend" / "requirements.txt"
    run(
        f'pip install -r "{req}" --target "{site_packages}" '
        '--no-compile',
    )
    # --target:   不装到系统 site-packages，直接装到分发包目录
    # --no-compile: 不生成 .pyc，节省体积
    print("[4/7] 安装依赖 → dist/Lib/site-packages/")


def copy_ffmpeg():
    """复制 ffmpeg"""
    # 确保有 ffmpeg.exe 放在根目录或系统 PATH 中
    ffmpeg_src = shutil.which("ffmpeg")
    if not ffmpeg_src:
        # 也可以手动指定路径
        ffmpeg_src = ROOT / "ffmpeg.exe"
    if not Path(ffmpeg_src).exists():
        raise FileNotFoundError("请将 ffmpeg.exe 放到项目根目录")
    
    ffmpeg_dir = DIST / "ffmpeg"
    ffmpeg_dir.mkdir(exist_ok=True)
    shutil.copy2(ffmpeg_src, ffmpeg_dir / "ffmpeg.exe")
    print("[5/7] 复制 ffmpeg → dist/ffmpeg/")

def build_frontend():
    """构建前端并复制到 static/"""
    frontend = ROOT / "frontend"
    run("npm run build", cwd=str(frontend))
    dist_static = frontend / "dist"
    shutil.copytree(dist_static, DIST / "static")
    print("[6/7] 前端构建完成 → dist/static/")

def create_launcher():
    """创建启动.bat"""
    bat_content = r'''@echo off
chcp 65001 >nul
title 视频下载器

setlocal
set "ROOT=%~dp0"

:: 使用自带的 Python，不依赖系统环境
set "PYTHON=%ROOT%python\python.exe"

:: 告诉 Python 去哪找依赖包和源码
set "PYTHONPATH=%ROOT%Lib\site-packages;%ROOT%src"

:: 让系统能找到 ffmpeg
set "PATH=%ROOT%ffmpeg;%PATH%"

:: 检查文件完整性
if not exist "%PYTHON%" (
    echo [错误] 未找到 Python 运行时，请重新解压
    pause & exit /b 1
)

echo 正在启动服务...
echo.

:: 自动打开浏览器
start "" http://localhost:8080

:: 启动服务
"%PYTHON%" -m uvicorn app.main:app --host 127.0.0.1 --port 8080 --app-dir "%ROOT%src"

pause
'''
    (DIST / "启动.bat").write_text(bat_content, encoding="utf-8")
    print("[7/7] 创建 启动.bat")

    
def create_config():
    """创建默认配置文件"""
    config = {
        "PORT": 8080,
        "HOST": "127.0.0.1",
        "DOWNLOAD_DIR": "downloads",
        "BILIBILI_COOKIE_FILE": "",
        "DEEPSEEK_API_KEY": ""
    }
    (DIST / "配置.json").write_text(
        json.dumps(config, ensure_ascii=False, indent=2),
        encoding="utf-8"
    )
    print("       创建 配置.json")

def show_result():
    """显示最终结构"""
    print(f"\n打包完成! 输出目录: {DIST}")
    print("\n目录结构:")

    for root, dirs, files in os.walk(str(DIST)):
        level = root.replace(str(DIST), '').count(os.sep)
        indent = '  ' * level
        name = os.path.basename(root)
        # 跳过 site-packages 内部细节
        if 'site-packages' in root and level > 2:
            if not dirs:
                print(f'{indent}└── {name}/ ({len(files)} 文件)')
            continue
        print(f'{indent}├── {name}/' if dirs or files else f'{indent}└── {name}')
    print(f"\n压缩分发: 将 {DIST.name}/ 目录打包为 zip 即可")

if __name__ == "__main__":
    clean()
    copy_backend()
    copy_python()
    install_deps()
    copy_ffmpeg()
    build_frontend()
    create_launcher()
    create_config()
    show_result()
