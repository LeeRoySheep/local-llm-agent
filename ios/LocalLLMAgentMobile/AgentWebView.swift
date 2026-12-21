// Copyright (C) 2026 Local LLM Agent contributors
// SPDX-License-Identifier: GPL-3.0-or-later

import SwiftUI
import WebKit

struct AgentWebView: UIViewRepresentable {
    let url: URL
    let reloadToken: UUID

    final class Coordinator {
        var lastLoadKey: String?
    }

    func makeCoordinator() -> Coordinator {
        Coordinator()
    }

    func makeUIView(context: Context) -> WKWebView {
        let configuration = WKWebViewConfiguration()
        configuration.allowsInlineMediaPlayback = true
        configuration.defaultWebpagePreferences.allowsContentJavaScript = true

        let webView = WKWebView(frame: .zero, configuration: configuration)
        webView.allowsBackForwardNavigationGestures = true
        webView.scrollView.keyboardDismissMode = .interactive
        #if DEBUG
        if #available(iOS 16.4, *) {
            webView.isInspectable = true
        }
        #endif
        return webView
    }

    func updateUIView(_ webView: WKWebView, context: Context) {
        let loadKey = "\(url.absoluteString)|\(reloadToken.uuidString)"
        guard context.coordinator.lastLoadKey != loadKey else { return }
        context.coordinator.lastLoadKey = loadKey
        webView.load(URLRequest(url: url, cachePolicy: .reloadIgnoringLocalCacheData))
    }
}
