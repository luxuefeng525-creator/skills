# -*- coding: utf-8 -*-
r"""外部可执行文件定位（ffmpeg / ffprobe）：环境变量 > PATH > 当前用户 WinGet 包目录。

优先读 FFMPEG_PATH / FFPROBE_PATH；其次 shutil.which；最后才查当前用户的
WinGet 安装目录（%LOCALAPPDATA%\Microsoft\WinGet\Packages\Gyan.FFmpeg*\*\bin）。
不再硬编码任何机器的用户名；非 Windows 或目录不存在时 glob 为空，安全跳过。
"""
import glob
import os
import shutil


def winget_ffmpeg_glob():
    """返回当前用户 WinGet 下 Gyan.FFmpeg 包的 bin 目录通配（不使用 --scope machine 路径）。"""
    local = os.environ.get("LOCALAPPDATA") or os.path.join(os.path.expanduser("~"), "AppData", "Local")
    return os.path.join(local, "Microsoft", "WinGet", "Packages", "Gyan.FFmpeg*", "*", "bin")


WINGET_GLOB = winget_ffmpeg_glob()


def find_bin(name):
    """按 环境变量 > PATH > WinGet 包目录 的顺序定位可执行文件；找不到返回 None。"""
    env = os.environ.get(name.upper() + "_PATH", "")
    if env and os.path.exists(env):
        return env
    w = shutil.which(name)
    if w:
        return w
    for d in glob.glob(winget_ffmpeg_glob()):
        cand = os.path.join(d, name + ".exe")
        if os.path.exists(cand):
            return cand
    return None
