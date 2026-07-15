# 时差时钟

macOS 菜单栏北京时间显示。系统时区不在中国时，一眼看到家里几点。

## 功能

- 菜单栏常驻显示北京时间（Asia/Shanghai），每分钟刷新
- 字体使用等宽数字系统字体，与系统时钟风格一致
- 点击图标显示完整日期，菜单打开期间每秒刷新
- 自定义 macOS 应用图标
- 支持 LaunchAgent 开机自启
- 无 Dock 图标

## 构建

```bash
bash build.sh
ditto ".build/Beijing Clock.app" "/Applications/Beijing Clock.app"
open "/Applications/Beijing Clock.app"
```

需要：macOS 13+ / Xcode Command Line Tools（`xcode-select --install`）

开发构建产物保存在隐藏的 `.build/` 目录，避免被 Spotlight 识别成第二个已安装应用。

## 开机自启

```bash
cp com.user.beijing-clock.plist ~/Library/LaunchAgents/
launchctl load ~/Library/LaunchAgents/com.user.beijing-clock.plist
```

卸载自启：

```bash
launchctl unload ~/Library/LaunchAgents/com.user.beijing-clock.plist
rm ~/Library/LaunchAgents/com.user.beijing-clock.plist
```

## GitHub

https://github.com/taozhe6/BeijingClock
