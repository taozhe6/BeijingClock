import Cocoa

final class ClockMenuItemView: NSView {
    let label = NSTextField(labelWithString: "")

    override init(frame frameRect: NSRect) {
        super.init(frame: frameRect)

        label.font = NSFont.menuFont(ofSize: 0)
        label.textColor = .disabledControlTextColor
        label.lineBreakMode = .byClipping
        label.maximumNumberOfLines = 1
        label.translatesAutoresizingMaskIntoConstraints = false
        addSubview(label)

        NSLayoutConstraint.activate([
            label.leadingAnchor.constraint(equalTo: leadingAnchor, constant: 8),
            label.trailingAnchor.constraint(lessThanOrEqualTo: trailingAnchor, constant: -8),
            label.centerYAnchor.constraint(equalTo: centerYAnchor)
        ])
    }

    required init?(coder: NSCoder) {
        nil
    }

    func update(title: String) {
        label.stringValue = title
        label.setAccessibilityLabel(title)
        let fitting = label.intrinsicContentSize
        let requiredWidth = ceil(fitting.width) + 16
        let requiredHeight = max(22, ceil(fitting.height) + 6)
        if frame.height == 0 || requiredWidth > frame.width {
            frame.size = NSSize(width: max(frame.width, requiredWidth), height: requiredHeight)
        }
        label.needsDisplay = true
        needsDisplay = true
        window?.displayIfNeeded()
    }
}

final class AppDel: NSObject, NSApplicationDelegate, NSMenuDelegate {
    private var statusItem: NSStatusItem!
    private var activityToken: NSObjectProtocol?
    private let minuteTimer = DispatchSource.makeTimerSource(flags: .strict, queue: .main)
    private var minuteTimerStarted = false
    private var secondTimer: Timer?

    private let menu = NSMenu()
    private let infoItem = NSMenuItem(title: "", action: nil, keyEquivalent: "")
    private let clockMenuView = ClockMenuItemView(frame: .zero)

    private lazy var menuBarFormatter: DateFormatter = {
        let formatter = DateFormatter()
        formatter.locale = Locale(identifier: "en_US_POSIX")
        formatter.timeZone = TimeZone(identifier: "Asia/Shanghai")
        formatter.dateFormat = "HH:mm"
        return formatter
    }()

    private lazy var detailFormatter: DateFormatter = {
        let formatter = DateFormatter()
        formatter.timeZone = TimeZone(identifier: "Asia/Shanghai")
        formatter.dateFormat = "yyyy-MM-dd EEEE HH:mm:ss"
        formatter.locale = Locale(identifier: "zh_CN")
        return formatter
    }()

    func applicationDidFinishLaunching(_ notification: Notification) {
        activityToken = ProcessInfo.processInfo.beginActivity(
            options: .userInitiatedAllowingIdleSystemSleep,
            reason: "Keep menu bar Beijing clock synchronized to wall-clock minutes"
        )

        statusItem = NSStatusBar.system.statusItem(withLength: NSStatusItem.variableLength)
        statusItem.button?.font = NSFont.monospacedDigitSystemFont(ofSize: 0, weight: .regular)

        infoItem.isEnabled = false
        infoItem.view = clockMenuView
        menu.delegate = self
        menu.addItem(infoItem)
        menu.addItem(.separator())
        menu.addItem(withTitle: "退出", action: #selector(NSApplication.terminate(_:)), keyEquivalent: "q")
        updateMenuDetail()
        statusItem.menu = menu

        minuteTimer.setEventHandler { [weak self] in
            self?.refreshClockAndScheduleNextMinute()
        }
        refreshClockAndScheduleNextMinute()
        minuteTimer.resume()
        minuteTimerStarted = true

        registerSystemObservers()
    }

    private func registerSystemObservers() {
        let wsCenter = NSWorkspace.shared.notificationCenter
        let wakeNotifications: [Notification.Name] = [
            NSWorkspace.didWakeNotification,
            NSWorkspace.screensDidWakeNotification,
            NSWorkspace.sessionDidBecomeActiveNotification
        ]
        for name in wakeNotifications {
            wsCenter.addObserver(
                self,
                selector: #selector(handleSystemClockOrWakeEvent(_:)),
                name: name,
                object: nil
            )
        }

        let defaultCenter = NotificationCenter.default
        let clockNotifications: [Notification.Name] = [
            .NSSystemClockDidChange,
            .NSSystemTimeZoneDidChange,
            .NSCalendarDayChanged
        ]
        for name in clockNotifications {
            defaultCenter.addObserver(
                self,
                selector: #selector(handleSystemClockOrWakeEvent(_:)),
                name: name,
                object: nil
            )
        }

        DistributedNotificationCenter.default().addObserver(
            self,
            selector: #selector(handleSystemClockOrWakeEvent(_:)),
            name: Notification.Name("com.apple.screenIsUnlocked"),
            object: nil
        )
    }

    @objc private func handleSystemClockOrWakeEvent(_ notification: Notification) {
        if Thread.isMainThread {
            refreshClockAndScheduleNextMinute()
        } else {
            DispatchQueue.main.async { [weak self] in
                self?.refreshClockAndScheduleNextMinute()
            }
        }
    }

    private func refreshClockAndScheduleNextMinute() {
        let now = Date()
        updateTime(now: now)
        if secondTimer != nil {
            updateMenuDetail(now: now)
        }
        scheduleNextMinute(after: now)
    }

    private func updateTime(now: Date = Date()) {
        statusItem.button?.title = menuBarFormatter.string(from: now)
    }

    private func scheduleNextMinute(after now: Date) {
        let nextBoundary = (floor(now.timeIntervalSince1970 / 60.0) + 1.0) * 60.0 + 0.02
        let wholeSeconds = floor(nextBoundary)
        let nanoseconds = Int((nextBoundary - wholeSeconds) * 1_000_000_000)
        let wallDeadline = DispatchWallTime(
            timespec: timespec(tv_sec: Int(wholeSeconds), tv_nsec: nanoseconds)
        )
        minuteTimer.schedule(wallDeadline: wallDeadline, leeway: .milliseconds(15))
    }

    private func updateMenuDetail(now: Date = Date()) {
        let title = "北京时间: \(detailFormatter.string(from: now))"
        clockMenuView.update(title: title)
    }

    private func scheduleNextSecond() {
        secondTimer?.invalidate()
        let now = Date()
        let nextSecond = Date(timeIntervalSince1970: floor(now.timeIntervalSince1970) + 1.01)
        let timer = Timer(fire: nextSecond, interval: 1.0, repeats: true) { [weak self] _ in
            let tickNow = Date()
            self?.updateMenuDetail(now: tickNow)
            self?.updateTime(now: tickNow)
        }
        timer.tolerance = 0.02
        RunLoop.main.add(timer, forMode: .common)
        secondTimer = timer
    }

    func menuWillOpen(_ menu: NSMenu) {
        refreshClockAndScheduleNextMinute()
        updateMenuDetail()
        scheduleNextSecond()
    }

    func menuDidClose(_ menu: NSMenu) {
        secondTimer?.invalidate()
        secondTimer = nil
    }

    func applicationWillTerminate(_ notification: Notification) {
        secondTimer?.invalidate()
        if minuteTimerStarted {
            minuteTimer.cancel()
        }
        if let token = activityToken {
            ProcessInfo.processInfo.endActivity(token)
        }
    }

    func applicationShouldTerminateAfterLastWindowClosed(_ sender: NSApplication) -> Bool {
        false
    }
}

let app = NSApplication.shared
let del = AppDel()
app.delegate = del
app.setActivationPolicy(.accessory)
app.run()
