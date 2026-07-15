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
        label.needsDisplay = true
        needsDisplay = true
        window?.displayIfNeeded()
    }
}

class AppDel: NSObject, NSApplicationDelegate, NSMenuDelegate {
    var statusItem: NSStatusItem!
    var minuteTimer: Timer?
    var secondTimer: Timer?

    let menu = NSMenu()
    let infoItem = NSMenuItem(title: "", action: nil, keyEquivalent: "")
    let clockMenuView = ClockMenuItemView(frame: .zero)

    lazy var menuBarFormatter: DateFormatter = {
        let formatter = DateFormatter()
        formatter.timeZone = TimeZone(identifier: "Asia/Shanghai")
        formatter.dateFormat = "HH:mm"
        return formatter
    }()

    lazy var detailFormatter: DateFormatter = {
        let formatter = DateFormatter()
        formatter.timeZone = TimeZone(identifier: "Asia/Shanghai")
        formatter.dateFormat = "yyyy-MM-dd EEEE HH:mm:ss"
        formatter.locale = Locale(identifier: "zh_CN")
        return formatter
    }()

    func applicationDidFinishLaunching(_ n: Notification) {
        statusItem = NSStatusBar.system.statusItem(withLength: NSStatusItem.variableLength)
        updateTime()
        scheduleMinuteTimer()

        infoItem.isEnabled = false
        menu.delegate = self
        menu.addItem(infoItem)
        menu.addItem(.separator())
        menu.addItem(withTitle: "退出", action: #selector(NSApplication.terminate(_:)), keyEquivalent: "q")

        updateMenuDetail()
        let standardMenuSize = menu.size
        let menuWithoutInfo = NSMenu()
        menuWithoutInfo.addItem(.separator())
        menuWithoutInfo.addItem(withTitle: "退出", action: nil, keyEquivalent: "q")
        let standardRowHeight = standardMenuSize.height - menuWithoutInfo.size.height
        let contentWidth = ceil(clockMenuView.label.intrinsicContentSize.width) + 16
        clockMenuView.frame = NSRect(
            x: 0,
            y: 0,
            width: max(menuWithoutInfo.size.width, contentWidth),
            height: standardRowHeight
        )
        infoItem.view = clockMenuView
        statusItem.menu = menu
    }

    func updateTime() {
        if let btn = statusItem.button {
            btn.title = menuBarFormatter.string(from: Date())
            btn.font = NSFont.monospacedDigitSystemFont(ofSize: 0, weight: .regular)
        }
    }

    func scheduleMinuteTimer() {
        let now = Date()
        let nextMinute = Date(
            timeIntervalSince1970: (floor(now.timeIntervalSince1970 / 60) + 1) * 60
        )
        let timer = Timer(fire: nextMinute, interval: 60, repeats: true) { [weak self] _ in
            self?.updateTime()
        }
        timer.tolerance = 0.5
        RunLoop.main.add(timer, forMode: .common)
        minuteTimer = timer
    }

    func updateMenuDetail() {
        let title = "北京时间: \(detailFormatter.string(from: Date()))"
        clockMenuView.update(title: title)
    }

    func startSecondTimer() {
        secondTimer?.invalidate()
        let timer = Timer(timeInterval: 1, repeats: true) { [weak self] _ in
            self?.updateMenuDetail()
        }
        timer.tolerance = 0.05
        RunLoop.main.add(timer, forMode: .common)
        secondTimer = timer
    }

    func menuWillOpen(_ menu: NSMenu) {
        updateMenuDetail()
        startSecondTimer()
    }

    func menuDidClose(_ menu: NSMenu) {
        secondTimer?.invalidate()
        secondTimer = nil
    }

    func applicationWillTerminate(_ notification: Notification) {
        minuteTimer?.invalidate()
        secondTimer?.invalidate()
    }

    func applicationShouldTerminateAfterLastWindowClosed(_ s: NSApplication) -> Bool { false }
}

let app = NSApplication.shared
let del = AppDel()
app.delegate = del
app.setActivationPolicy(.accessory)
app.run()
