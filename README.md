# 时差时钟

macOS 菜单栏北京时间显示。系统时区不在中国时，一眼看到家里几点。

## 功能

- 菜单栏常驻显示北京时间（Asia/Shanghai）
- 字体匹配系统时钟风格
- 点击显示完整日期
- 开机自启（LaunchAgent）
- 不占 Dock，30 秒刷新

## 构建

```bash
bash build.sh
cp -r "Beijing Clock.app" /Applications/
open "Beijing Clock.app"
```

需要: macOS 13+ / Xcode Command Line Tools

## 开机自启

```bash
cp com.user.beijing-clock.plist ~/Library/LaunchAgents/
launchctl load ~/Library/LaunchAgents/com.user.beijing-clock.plist
```
