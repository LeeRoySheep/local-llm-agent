// Copyright (C) 2026 Local LLM Agent contributors
// SPDX-License-Identifier: GPL-3.0-or-later

import SwiftUI

struct ContentView: View {
    @EnvironmentObject private var model: AgentAppModel

    var body: some View {
        NavigationStack {
            Group {
                if model.connected, let backendURL = model.backendURL {
                    AgentWebView(url: backendURL, reloadToken: model.reloadToken)
                        .ignoresSafeArea(edges: .bottom)
                } else {
                    ConnectionView()
                }
            }
            .navigationTitle("Local LLM Agent")
            .navigationBarTitleDisplayMode(.inline)
            .toolbar {
                ToolbarItem(placement: .topBarLeading) {
                    Image(systemName: model.connected ? "checkmark.circle.fill" : "circle.dashed")
                        .foregroundStyle(model.connected ? .green : .secondary)
                        .accessibilityLabel(model.statusText)
                }
                ToolbarItem(placement: .topBarTrailing) {
                    Menu {
                        Text(model.activeModelText)
                        Text(model.statusText)
                        Divider()
                        Button {
                            model.reload()
                        } label: {
                            Label("Reload", systemImage: "arrow.clockwise")
                        }
                        Button {
                            model.editConnection()
                        } label: {
                            Label("Backend URL", systemImage: "network")
                        }
                        Divider()
                        Button(role: .destructive) {
                            Task { await model.stopServer() }
                        } label: {
                            Label("Stop Server", systemImage: "stop.circle")
                        }
                    } label: {
                        Image(systemName: "ellipsis.circle")
                    }
                }
            }
        }
        .task {
            await model.connect()
        }
    }
}

private struct ConnectionView: View {
    @EnvironmentObject private var model: AgentAppModel
    @FocusState private var urlFieldFocused: Bool

    var body: some View {
        Form {
            Section {
                TextField("http://127.0.0.1:8765", text: $model.backendURLString)
                    .keyboardType(.URL)
                    .textInputAutocapitalization(.never)
                    .autocorrectionDisabled()
                    .submitLabel(.go)
                    .focused($urlFieldFocused)
                    .onSubmit(connect)
                Button {
                    connect()
                } label: {
                    if model.checking {
                        ProgressView()
                    } else {
                        Label("Connect", systemImage: "bolt.horizontal.circle")
                    }
                }
                .disabled(model.checking)
            } header: {
                Text("Agent backend")
            } footer: {
                Text(connectionHint)
            }

            Section("Status") {
                LabeledContent("State", value: model.statusText)
                LabeledContent("Model", value: model.activeModelText)
                LabeledContent("Tools", value: model.toolCount.formatted())
                if let errorText = model.errorText {
                    Text(errorText)
                        .foregroundStyle(.red)
                }
            }

            Section("Current iOS phase") {
                Text("This build is a native companion shell for the existing agent backend. It displays the full local agent UI inside the app. Standalone on-device model execution is a later phase.")
            }
        }
        .onAppear { urlFieldFocused = !model.connected }
    }

    private var connectionHint: String {
        #if targetEnvironment(simulator)
        return "In the iOS Simulator, http://127.0.0.1:8765 reaches the backend running on this Mac."
        #else
        return "On a physical iPad or iPhone, enter this Mac's LAN address, for example http://192.168.1.20:8765. The backend must explicitly listen on the network interface."
        #endif
    }

    private func connect() {
        urlFieldFocused = false
        Task { await model.connect() }
    }
}

#Preview {
    ContentView()
        .environmentObject(AgentAppModel())
}
