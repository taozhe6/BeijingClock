import Cocoa

class AppDel: NSObject, NSApplicationDelegate {
    var statusItem: NSStatusItem!
    var timer: Timer?

    func applicationDidFinishLaunching(_ n: Notification) {
        statusItem = NSStatusBar.system.statusItem(withLength: NSStatusItem.variableLength)
        updateTime()
        timer = Timer.scheduledTimer(withTimeInterval: 30, repeats: true) { [weak self] _ in
            self?.updateTime()
        }
        RunLoop.main.add(timer!, forMode: .common)

        if let btn = statusItem.button {
            btn.action = #selector(showMenu)
            btn.sendAction(on: [.leftMouseUp, .rightMouseUp])
        }
    }

    func updateTime() {
        let fmt = DateFormatter()
        fmt.timeZone = TimeZone(identifier: "Asia/Shanghai")
        fmt.dateFormat = "HH:mm"
        let timeStr = fmt.string(from: Date())

        if let btn = statusItem.button {
            let attributed = NSMutableAttributedString(string: timeStr)
            let font = NSFont.monospacedDigitSystemFont(ofSize: 0, weight: .regular)
            attributed.addAttribute(.font, value: font,
                                    range: NSRange(location: 0, length: attributed.length))
            btn.attributedTitle = attributed
        }
    }

    @objc func showMenu() {
        let menu = NSMenu()

        let fmt = DateFormatter()
        fmt.timeZone = TimeZone(identifier: "Asia/Shanghai")
        fmt.dateFormat = "yyyy-MM-dd EEEE HH:mm:ss"
        fmt.locale = Locale(identifier: "zh_CN")
        let detail = fmt.string(from: Date())

        let infoItem = NSMenuItem(title: "北京时间: \(detail)", action: nil, keyEquivalent: "")
        infoItem.isEnabled = false
        menu.addItem(infoItem)
        menu.addItem(.separator())
        menu.addItem(withTitle: "退出", action: #selector(NSApplication.terminate(_:)), keyEquivalent: "q")

        statusItem.menu = menu
        statusItem.button?.performClick(nil)
        DispatchQueue.main.async { [weak self] in
            self?.statusItem.menu = nil
        }
    }

    func applicationShouldTerminateAfterLastWindowClosed(_ s: NSApplication) -> Bool { false }
}

let app = NSApplication.shared
let del = AppDel()
app.delegate = del
app.setActivationPolicy(.accessory)
app.run()
