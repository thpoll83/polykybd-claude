// Text Input Source steps for the macOS test.
//   tis find TEXT | register PATH | enable ID | disable ID | select ID | current
//   tis translate ID      what the layout's data types (UCKeyTranslate)
//   tis type ID [tap]     real key events into a text view of this process
//   tis watch TEXT SEC    does a RUNNING process see a layout appear?
import AppKit
import Carbon

func str(_ s: TISInputSource, _ k: CFString) -> String {
    guard let p = TISGetInputSourceProperty(s, k) else { return "-" }
    let v = Unmanaged<CFTypeRef>.fromOpaque(p).takeUnretainedValue()
    return "\(v)"
}
func all(_ installed: Bool) -> [TISInputSource] {
    return TISCreateInputSourceList(nil, installed)?.takeRetainedValue() as? [TISInputSource] ?? []
}
func describe(_ s: TISInputSource) -> String {
    return "\(str(s, kTISPropertyInputSourceID)) name=\(str(s, kTISPropertyLocalizedName))"
        + " enabled=\(str(s, kTISPropertyInputSourceIsEnabled))"
        + " enableCapable=\(str(s, kTISPropertyInputSourceIsEnableCapable))"
        + " selected=\(str(s, kTISPropertyInputSourceIsSelected))"
}
func find(_ id: String) -> TISInputSource? {
    _ = all(true)
    return all(true).first { str($0, kTISPropertyInputSourceID) == id }
}
func matches(_ t: String) -> [String] {
    return all(true).map(describe).filter { $0.lowercased().contains(t.lowercased()) }
}
func current() -> String {
    return describe(TISCopyCurrentKeyboardInputSource().takeRetainedValue())
}

func translate(_ s: TISInputSource) -> String {
    guard let p = TISGetInputSourceProperty(s, kTISPropertyUnicodeKeyLayoutData) else {
        return "no layout data"
    }
    let data = Unmanaged<CFData>.fromOpaque(p).takeUnretainedValue() as Data
    var dead: UInt32 = 0
    func key(_ code: UInt16, _ mods: UInt32) -> String {
        var buf = [UniChar](repeating: 0, count: 16)
        var n = 0
        let r = data.withUnsafeBytes { raw in
            UCKeyTranslate(raw.bindMemory(to: UCKeyboardLayout.self).baseAddress!, code,
                           UInt16(kUCKeyActionDown), mods, UInt32(LMGetKbdType()), 0, &dead,
                           16, &n, &buf)
        }
        return r == noErr ? String(utf16CodeUnits: buf, count: n) : "err\(r)"
    }
    let tests: [(String, UInt16, UInt32, String)] = [
        ("Q", 12, 0, "ŧ"), ("Shift+Q", 12, 2, "Ŧ"), ("Option+Q", 12, 8, "@"),
        ("Shift+Option+Q", 12, 10, "Ω"), ("Caps Q", 12, 4, "Ŧ"), ("Caps R", 15, 4, "1"),
        ("combining mark", 0, 0, "\u{094D}"), ("two characters", 1, 0, "\u{0915}\u{094D}"),
        ("three characters", 1, 2, "\u{0915}\u{094D}\u{0937}"), ("emoji", 2, 0, "\u{1F600}"),
        ("four characters", 2, 2, "abcd")]
    var bad: [String] = [], q = "", ok = 0
    for (name, code, mods, want) in tests {
        let got = key(code, mods)
        if name == "Q" { q = got }
        if got.unicodeScalars.elementsEqual(want.unicodeScalars) { ok += 1 } else { bad.append("\(name): \(got.debugDescription)") }
    }
    let first = key(39, 0), second = key(14, 0)
    if first.isEmpty && second == "é" { ok += 1 } else { bad.append("dead key: \(first)|\(second)") }
    return "\(ok)/\(tests.count + 1) Q=\(q) bad=\(bad)"
}

func type(_ id: String, _ tap: Bool) {
    let app = NSApplication.shared
    app.setActivationPolicy(.regular)
    let win = NSWindow(contentRect: NSRect(x: 100, y: 100, width: 500, height: 200),
                       styleMask: [.titled], backing: .buffered, defer: false)
    let view = NSTextView(frame: win.contentView!.bounds)
    win.contentView!.addSubview(view)
    win.makeKeyAndOrderFront(nil)
    win.makeFirstResponder(view)
    app.activate(ignoringOtherApps: true)
    func pump(_ sec: Double) {
        let end = Date(timeIntervalSinceNow: sec)
        while let e = app.nextEvent(matching: .any, until: end, inMode: .default, dequeue: true) {
            app.sendEvent(e)
        }
    }
    pump(1.0)
    guard let s = find(id) else { print("not found"); return }
    print("select", TISSelectInputSource(s), current())
    pump(0.5)
    let src = CGEventSource(stateID: .hidSystemState)
    let keys: [(UInt16, CGEventFlags)] = [(12, []), (12, .maskShift), (12, .maskAlternate),
        (12, [.maskShift, .maskAlternate]), (12, .maskAlphaShift), (1, []), (1, .maskShift),
        (2, []), (39, []), (14, []), (0, [])]
    for (code, flags) in keys {
        for down in [true, false] {
            guard let e = CGEvent(keyboardEventSource: src, virtualKey: code, keyDown: down) else { continue }
            e.flags = flags
            if tap { e.post(tap: .cghidEventTap) } else if let n = NSEvent(cgEvent: e) { win.sendEvent(n) }
            pump(0.05)
        }
    }
    pump(0.5)
    let want = "ŧŦ@ΩŦ\u{0915}\u{094D}\u{0915}\u{094D}\u{0937}\u{1F600}é\u{094D}"
    print("typed \(view.string.debugDescription) ok=\(view.string.unicodeScalars.elementsEqual(want.unicodeScalars))",
          "active=\(app.isActive) trusted=\(AXIsProcessTrusted())")
}

setbuf(stdout, nil)
let a = CommandLine.arguments
switch a[1] {
case "find": print("first query:", matches(a[2]).isEmpty ? "NOT LISTED" : "listed"); print(matches(a[2]).isEmpty ? "NOT LISTED" : matches(a[2]).joined(separator: "\n"))
case "register": print("TISRegisterInputSource", TISRegisterInputSource(URL(fileURLWithPath: a[2]) as CFURL),
                       "same process:", matches("polykybd"))
case "enable": print("enable", find(a[2]).map { TISEnableInputSource($0) } ?? -1)
case "enablewait":
    // Enable, stay alive for some seconds, and list the windows that are on screen.
    guard let s = find(a[2]) else { print("not found"); exit(0) }
    print("enable", TISEnableInputSource(s))
    for _ in 0..<4 {
        RunLoop.current.run(until: Date(timeIntervalSinceNow: 1))
        print(find(a[2]).map(describe) ?? "gone")
    }
    print("select", find(a[2]).map { TISSelectInputSource($0) } ?? -1, current())
    let w = CGWindowListCopyWindowInfo([.optionOnScreenOnly], kCGNullWindowID) as? [[String: Any]] ?? []
    print("windows:", w.map { "\($0["kCGWindowOwnerName"] ?? "?")/\($0["kCGWindowName"] ?? "")" })
case "disable": print("disable", find(a[2]).map { TISDisableInputSource($0) } ?? -1)
case "select": print("select", find(a[2]).map { TISSelectInputSource($0) } ?? -1, current())
case "current": print(current())
case "translate": print(find(a[2]).map(translate) ?? "not found")
case "type": type(a[2], a.count > 3)
case "watch":
    let end = Date(timeIntervalSinceNow: Double(a[3])!)
    var last = "?"
    while Date() < end {
        RunLoop.current.run(until: Date(timeIntervalSinceNow: 0.5))
        let now = matches(a[2]).joined(separator: "; ")
        if now != last { print("watch:", now.isEmpty ? "NOT LISTED" : now); last = now }
    }
default: print("unknown")
}
