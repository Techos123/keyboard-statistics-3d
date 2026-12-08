# 3D 键盘统计

Windows 托盘程序持续统计键盘按键次数，并在本机 3D 键盘网页中显示三个月内的累计次数。页面根据次数加深键帽颜色，并在新按键到达时播放按下动画。

## 功能

- 登录 Windows 后自动启动并开始记录，关闭或最小化统计窗口后继续驻留托盘。
- 通过 Windows Raw Input 统计键盘和鼠标点击，可区分左右 Shift 和 Ctrl。
- 统计数据保存在 `%APPDATA%\KeyboardStatistics\activity.db`，只写入按键类别和累计次数，不保存输入内容。
- 3D 网页由本机接口提供，默认地址为 `http://127.0.0.1:8766/`。
- 托盘菜单可打开网页和统计窗口、暂停记录、切换开机启动或退出。

## 安装

运行 `安装键盘统计.cmd`。程序会安装到当前用户目录并加入当前用户的开机启动。也可直接运行 `installers/KeyboardStatistics.exe`。

## 开发和打包

Windows 构建需要 Python 3.13、Node.js 和 npm。在 `web` 目录安装 npm 依赖并运行 `build_windows.ps1`。脚本会构建网页并生成 `installers/KeyboardStatistics.exe`。

在 PowerShell 中运行 `npm ci` 和 `.\build_windows.ps1`。运行 `安装键盘统计.cmd` 可安装或更新构建结果。网页、Windows 采集与记录端源码位于 `web` 目录。

键位布局参考 [键位.png](键位.png)。XAssistant 原项目见 [GitHub](https://github.com/xuhk/XAssistant)。

3D 页面使用 Three.js，许可证见 [第三方声明](THIRD_PARTY_NOTICES.md)。
