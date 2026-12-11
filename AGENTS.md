# BeijingClock 项目协作与工程规范

本仓库维护 macOS 菜单栏常驻北京时间应用（`BeijingClock.swift`），遵循共享技能 `/Users/taozhe/Projects/.agents/skills/macos-swift-ui/SKILL.md` 的纯原生 AppKit 视觉、交互与零抢焦点底线。

## 一、核心运行不变量

1. 菜单栏状态项（`NSStatusItem`）常驻显示 `Asia/Shanghai` 时区并启用等宽数字（`NSFont.monospacedDigitSystemFont`），维持分钟跳变零横向晃动与极简横向宽度占用。
2. 休眠唤醒、屏幕解锁、系统时钟与时区变更统一立即对齐下一整分墙钟边界（`DispatchWallTime`）；秒级 `Timer` 仅在下拉菜单打开期间（`menuWillOpen` 至 `menuDidClose`）挂载，闭菜单即刻销毁以保持待机零唤醒开销。
3. 应用维持 `LSUIElement = true`（`.accessory` 无程序坞图标），开发编译产物统一隔离在隐藏 `.build/` 目录防 Spotlight 重复索引；重编替换 `/Applications/Beijing Clock.app` 后保持 `open -g` 后台无感拉起。
4. 纯视觉 UI 细节按 Apple HIG 直接打磨；涉及菜单栏显示格式、胶囊造型或点击交互语义变更前先列明封闭选项等待拍板。

## 二、四维工单体系与母版基准记录

1. 账号名下未设独立 GitHub `Template repository`，全仓四维 Issue 网页表单（`.github/ISSUE_TEMPLATE/{1-bug,2-improvement,3-feature,4-task,config}.yml`）与命令行门禁（`ops/issues.py`）统一以 `taozhe6/GI_Steward`（`/Users/taozhe/Projects/GI_Steward`）为母版基准仓同步派生。
2. 每张开放工单挂齐四维正交标签：优先级（`P0..P3`）、类型（`type:bug|improvement|feature|task`）、模块域（`area:menubar|icon|timer|build`）与状态门禁（`status:triage|needs-decision|ready|in-progress|blocked`）。网页端手动建单仅初始已知项带 `*` 必填，Agent 命令行统一经 `python3 ops/issues.py` 读写并校验全表单字段。
