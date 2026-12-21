// Copyright (C) 2026 Local LLM Agent contributors
// SPDX-License-Identifier: GPL-3.0-or-later

import Foundation

struct BackendHealth: Decodable {
    struct ActiveConfiguration: Decodable {
        let provider: String?
        let model: String?
        let context_length: Int?
        let parallel: Int?
    }

    let ok: Bool
    let active: ActiveConfiguration
    let lmstudio_token_configured: Bool?
    let tools: [String]
}

enum AgentAppError: LocalizedError {
    case invalidBackendURL
    case invalidResponse
    case serverError(Int)

    var errorDescription: String? {
        switch self {
        case .invalidBackendURL:
            return "Enter a valid backend URL such as http://127.0.0.1:8765."
        case .invalidResponse:
            return "The backend returned an unexpected response."
        case .serverError(let code):
            return "The backend returned HTTP \(code)."
        }
    }
}

@MainActor
final class AgentAppModel: ObservableObject {
    @Published var backendURLString: String
    @Published private(set) var connected = false
    @Published private(set) var checking = false
    @Published private(set) var statusText = "Not connected"
    @Published private(set) var activeModelText = "No model reported"
    @Published private(set) var toolCount = 0
    @Published private(set) var errorText: String?
    @Published var reloadToken = UUID()

    private let defaultsKey = "backendURLString"
    private let session = URLSession.shared

    init() {
        backendURLString = UserDefaults.standard.string(forKey: defaultsKey) ?? "http://127.0.0.1:8765"
    }

    var backendURL: URL? {
        normalizeBackendURL(backendURLString)
    }

    func connect() async {
        checking = true
        errorText = nil
        defer { checking = false }

        do {
            guard let baseURL = backendURL else { throw AgentAppError.invalidBackendURL }
            let request = URLRequest(url: baseURL.appendingPathComponent("health"), cachePolicy: .reloadIgnoringLocalCacheData, timeoutInterval: 8)
            let (data, response) = try await session.data(for: request)
            guard let http = response as? HTTPURLResponse else { throw AgentAppError.invalidResponse }
            guard (200..<300).contains(http.statusCode) else { throw AgentAppError.serverError(http.statusCode) }
            let health = try JSONDecoder().decode(BackendHealth.self, from: data)
            guard health.ok else { throw AgentAppError.invalidResponse }

            connected = true
            toolCount = health.tools.count
            let provider = health.active.provider ?? "unknown provider"
            let model = health.active.model ?? "no active model"
            activeModelText = "\(provider) / \(model)"
            statusText = "Connected · \(toolCount) tools"
            backendURLString = normalizedURLString(baseURL)
            UserDefaults.standard.set(backendURLString, forKey: defaultsKey)
        } catch {
            connected = false
            toolCount = 0
            activeModelText = "No model reported"
            statusText = "Backend unavailable"
            errorText = error.localizedDescription
        }
    }

    func reload() {
        reloadToken = UUID()
        Task { await connect() }
    }

    func editConnection() {
        connected = false
        statusText = "Not connected"
    }

    func stopServer() async {
        guard let baseURL = backendURL else {
            errorText = AgentAppError.invalidBackendURL.localizedDescription
            return
        }
        let stopURL = baseURL
            .appendingPathComponent("api")
            .appendingPathComponent("server")
            .appendingPathComponent("stop")
        var request = URLRequest(url: stopURL, timeoutInterval: 8)
        request.httpMethod = "POST"
        request.setValue("application/json", forHTTPHeaderField: "Content-Type")
        request.httpBody = Data("{}".utf8)
        do {
            let (_, response) = try await session.data(for: request)
            guard let http = response as? HTTPURLResponse, (200..<300).contains(http.statusCode) else {
                throw AgentAppError.invalidResponse
            }
            connected = false
            statusText = "Backend stopped"
            activeModelText = "No model reported"
            toolCount = 0
            errorText = nil
        } catch {
            statusText = "Backend unavailable"
            connected = false
            errorText = error.localizedDescription
        }
    }

    private func normalizeBackendURL(_ rawValue: String) -> URL? {
        var value = rawValue.trimmingCharacters(in: .whitespacesAndNewlines)
        guard !value.isEmpty else { return nil }
        if !value.contains("://") {
            value = "http://" + value
        }
        guard var components = URLComponents(string: value),
              let scheme = components.scheme?.lowercased(),
              ["http", "https"].contains(scheme),
              components.host != nil else {
            return nil
        }
        components.path = components.path == "/" ? "" : components.path
        components.query = nil
        components.fragment = nil
        return components.url
    }

    private func normalizedURLString(_ url: URL) -> String {
        url.absoluteString.trimmingCharacters(in: CharacterSet(charactersIn: "/"))
    }
}
