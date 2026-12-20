// Copyright (C) 2026 Local LLM Agent contributors
// SPDX-License-Identifier: GPL-3.0-or-later
import Cocoa
import WebKit

final class BackendController {
    let backendDirectory: URL
    let supportDirectory: URL
    let configFile: URL
    let logFile: URL
    let healthURL = URL(string: "http://127.0.0.1:8765/health")!
    private(set) var process: Process?
    private(set) var ownsServer = false
    var onReady: (() -> Void)?
    var onFailure: ((String) -> Void)?
    private var waitAttempts = 0
    private var didNotifyReady = false

    init() {
        let resources = Bundle.main.resourceURL ?? Bundle.main.bundleURL
        backendDirectory = resources.appendingPathComponent("app", isDirectory: true)
        let baseSupport = FileManager.default.urls(for: .applicationSupportDirectory, in: .userDomainMask).first!
        supportDirectory = baseSupport.appendingPathComponent("LocalLLMAgent", isDirectory: true)
        configFile = supportDirectory.appendingPathComponent(".env")
        logFile = FileManager.default.homeDirectoryForCurrentUser
            .appendingPathComponent("Library", isDirectory: true)
            .appendingPathComponent("Logs", isDirectory: true)
            .appendingPathComponent("LocalLLMAgent.log")
    }

    func checkHealth(completion: @escaping (Bool) -> Void) {
        var request = URLRequest(url: healthURL)
        request.timeoutInterval = 0.8
        URLSession.shared.dataTask(with: request) { _, response, _ in
            let ok = (response as? HTTPURLResponse).map { 200..<500 ~= $0.statusCode } ?? false
            completion(ok)
        }.resume()
    }

    func start() {
        checkHealth { [weak self] alreadyRunning in
            DispatchQueue.main.async {
                guard let self else { return }
                if alreadyRunning {
                    self.ownsServer = false
                    self.didNotifyReady = true
                    self.onReady?()
                    return
                }
                do {
                    try self.prepareRuntimeFiles()
                    try self.launchBackend()
                    self.waitForBackend()
                } catch {
                    self.onFailure?("Could not start the backend: \(error.localizedDescription)\n\nLog: \(self.logFile.path)")
                }
            }
        }
    }

    private func prepareRuntimeFiles() throws {
        let fileManager = FileManager.default
        try fileManager.createDirectory(at: supportDirectory, withIntermediateDirectories: true)
        if !fileManager.fileExists(atPath: configFile.path) {
            let template = backendDirectory.appendingPathComponent(".env.example")
            if fileManager.fileExists(atPath: template.path) {
                try fileManager.copyItem(at: template, to: configFile)
            } else {
                try "# Local LLM Agent configuration\nLM_STUDIO_URL=http://127.0.0.1:1234/v1\n".write(to: configFile, atomically: true, encoding: .utf8)
            }
            try fileManager.setAttributes([.posixPermissions: 0o600], ofItemAtPath: configFile.path)
        }
    }

    private func launchBackend() throws {
        let child = Process()
        child.executableURL = URL(fileURLWithPath: "/usr/bin/env")
        child.arguments = ["python3", backendDirectory.appendingPathComponent("app.py").path]
        child.currentDirectoryURL = backendDirectory

        var environment = ProcessInfo.processInfo.environment
        environment["AGENT_ENV_FILE"] = configFile.path
        environment["AGENT_STATE_DIR"] = supportDirectory.path
        environment["LOCAL_LLM_AGENT_NO_BROWSER"] = "1"
        child.environment = environment

        FileManager.default.createFile(atPath: logFile.path, contents: nil)
        if let logHandle = try? FileHandle(forWritingTo: logFile) {
            logHandle.truncateFile(atOffset: 0)
            child.standardOutput = logHandle
            child.standardError = logHandle
        }

        child.terminationHandler = { [weak self] finished in
            DispatchQueue.main.async {
                guard let self, self.process == finished else { return }
                self.process = nil
                if !self.didNotifyReady {
                    self.onFailure?("The backend stopped before it became ready. Check \(self.logFile.path)")
                } else {
                    NSApp.terminate(nil)
                }
            }
        }

        try child.run()
        process = child
        ownsServer = true
    }

    private func waitForBackend() {
        waitAttempts = 0
        pollBackend()
    }

    private func pollBackend() {
        waitAttempts += 1
        checkHealth { [weak self] running in
            DispatchQueue.main.async {
                guard let self else { return }
                if running {
                    self.didNotifyReady = true
                    self.onReady?()
                    return
                }
                if self.waitAttempts >= 75 {
                    self.onFailure?("The backend did not respond within 60 seconds. Check \(self.logFile.path)")
                    return
                }
                DispatchQueue.main.asyncAfter(deadline: .now() + 0.8) {
                    self.pollBackend()
                }
            }
        }
    }

    func requestServerStop(using webView: WKWebView?, completion: @escaping () -> Void) {
        guard let webView else {
            stopChild()
            completion()
            return
        }
        let script = "fetch('/api/server/stop',{method:'POST',headers:{'Content-Type':'application/json'},body:'{}'}).then(()=>true).catch(()=>false)"
        webView.evaluateJavaScript(script) { _, _ in
            DispatchQueue.main.asyncAfter(deadline: .now() + 0.7) {
                self.stopChild()
                completion()
            }
        }
    }

    func stopChild() {
        guard let child = process, child.isRunning else { return }
        child.terminate()
        DispatchQueue.global().asyncAfter(deadline: .now() + 2) {
            if child.isRunning {
                kill(child.processIdentifier, SIGKILL)
            }
        }
    }
}

final class AppDelegate: NSObject, NSApplicationDelegate, NSWindowDelegate, WKNavigationDelegate {
    private var window: NSWindow!
    private var webView: WKWebView!
    private var statusLabel: NSTextField!
    private let backend = BackendController()

    func applicationDidFinishLaunching(_ notification: Notification) {
        createWindow()
        backend.onReady = { [weak self] in
            guard let self else { return }
            self.statusLabel.stringValue = self.backend.ownsServer ? "Connected to bundled backend" : "Connected to existing local server"
            self.webView.load(URLRequest(url: URL(string: "http://127.0.0.1:8765/")!))
        }
        backend.onFailure = { [weak self] message in
            guard let self else { return }
            self.statusLabel.stringValue = "Backend unavailable"
            let alert = NSAlert()
            alert.messageText = "Local LLM Agent could not start"
            alert.informativeText = message
            alert.alertStyle = .critical
            alert.addButton(withTitle: "Quit")
            alert.runModal()
            NSApp.terminate(nil)
        }
        backend.start()
    }

    private func createWindow() {
        let frame = NSRect(x: 0, y: 0, width: 1120, height: 780)
        window = NSWindow(
            contentRect: frame,
            styleMask: [.titled, .closable, .miniaturizable, .resizable],
            backing: .buffered,
            defer: false
        )
        window.title = "Local LLM Agent"
        window.center()
        window.delegate = self
        window.setFrameAutosaveName("LocalLLMAgentMainWindow")

        let root = NSView(frame: frame)
        window.contentView = root

        let toolbar = NSView()
        toolbar.translatesAutoresizingMaskIntoConstraints = false
        root.addSubview(toolbar)

        statusLabel = NSTextField(labelWithString: "Starting local backend…")
        statusLabel.translatesAutoresizingMaskIntoConstraints = false
        statusLabel.textColor = .secondaryLabelColor
        statusLabel.font = .systemFont(ofSize: 12)
        toolbar.addSubview(statusLabel)

        let reloadButton = NSButton(title: "Reload", target: self, action: #selector(reloadPage))
        reloadButton.translatesAutoresizingMaskIntoConstraints = false
        reloadButton.bezelStyle = .rounded
        toolbar.addSubview(reloadButton)

        let browserButton = NSButton(title: "Open in Browser", target: self, action: #selector(openInBrowser))
        browserButton.translatesAutoresizingMaskIntoConstraints = false
        browserButton.bezelStyle = .rounded
        toolbar.addSubview(browserButton)

        let logoutButton = NSButton(title: "Log out & Quit", target: self, action: #selector(logoutAndQuit))
        logoutButton.translatesAutoresizingMaskIntoConstraints = false
        logoutButton.bezelStyle = .rounded
        logoutButton.contentTintColor = .systemRed
        toolbar.addSubview(logoutButton)

        let configuration = WKWebViewConfiguration()
        configuration.defaultWebpagePreferences.allowsContentJavaScript = true
        webView = WKWebView(frame: .zero, configuration: configuration)
        webView.navigationDelegate = self
        webView.translatesAutoresizingMaskIntoConstraints = false
        root.addSubview(webView)

        NSLayoutConstraint.activate([
            toolbar.topAnchor.constraint(equalTo: root.topAnchor),
            toolbar.leadingAnchor.constraint(equalTo: root.leadingAnchor),
            toolbar.trailingAnchor.constraint(equalTo: root.trailingAnchor),
            toolbar.heightAnchor.constraint(equalToConstant: 42),

            statusLabel.leadingAnchor.constraint(equalTo: toolbar.leadingAnchor, constant: 12),
            statusLabel.centerYAnchor.constraint(equalTo: toolbar.centerYAnchor),

            logoutButton.trailingAnchor.constraint(equalTo: toolbar.trailingAnchor, constant: -12),
            logoutButton.centerYAnchor.constraint(equalTo: toolbar.centerYAnchor),
            browserButton.trailingAnchor.constraint(equalTo: logoutButton.leadingAnchor, constant: -8),
            browserButton.centerYAnchor.constraint(equalTo: toolbar.centerYAnchor),
            reloadButton.trailingAnchor.constraint(equalTo: browserButton.leadingAnchor, constant: -8),
            reloadButton.centerYAnchor.constraint(equalTo: toolbar.centerYAnchor),
            statusLabel.trailingAnchor.constraint(lessThanOrEqualTo: reloadButton.leadingAnchor, constant: -12),

            webView.topAnchor.constraint(equalTo: toolbar.bottomAnchor),
            webView.leadingAnchor.constraint(equalTo: root.leadingAnchor),
            webView.trailingAnchor.constraint(equalTo: root.trailingAnchor),
            webView.bottomAnchor.constraint(equalTo: root.bottomAnchor),
        ])

        window.makeKeyAndOrderFront(nil)
        NSApp.activate(ignoringOtherApps: true)
    }

    @objc private func reloadPage() {
        webView.reload()
    }

    @objc private func openInBrowser() {
        NSWorkspace.shared.open(URL(string: "http://127.0.0.1:8765/")!)
    }

    @objc private func logoutAndQuit() {
        statusLabel.stringValue = "Logging out and stopping backend…"
        backend.requestServerStop(using: webView) {
            NSApp.terminate(nil)
        }
    }

    func applicationWillTerminate(_ notification: Notification) {
        backend.stopChild()
    }

    func windowWillClose(_ notification: Notification) {
        if backend.ownsServer {
            backend.stopChild()
        }
        NSApp.terminate(nil)
    }

    func applicationShouldTerminateAfterLastWindowClosed(_ sender: NSApplication) -> Bool {
        true
    }

    func webView(_ webView: WKWebView, didFinish navigation: WKNavigation!) {
        statusLabel.stringValue = backend.ownsServer ? "Connected to bundled backend" : "Connected to existing local server"
    }

    func webView(_ webView: WKWebView, didFail navigation: WKNavigation!, withError error: Error) {
        statusLabel.stringValue = "Page load failed: \(error.localizedDescription)"
    }

    func webView(_ webView: WKWebView, didFailProvisionalNavigation navigation: WKNavigation!, withError error: Error) {
        statusLabel.stringValue = "Page load failed: \(error.localizedDescription)"
    }
}

let app = NSApplication.shared
let delegate = AppDelegate()
app.delegate = delegate
app.setActivationPolicy(.regular)
app.run()
