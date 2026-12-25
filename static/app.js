// Copyright (C) 2026 Local LLM Agent contributors
// SPDX-License-Identifier: GPL-3.0-or-later
const chat = document.getElementById('chat');
const input = document.getElementById('input');
const form = document.getElementById('form');
const sendButton = document.getElementById('send');
const statusBox = document.getElementById('status');
const activeModel = document.getElementById('activeModel');
const settingsModal = document.getElementById('settingsModal');
const settingsButton = document.getElementById('settingsButton');
const closeSettings = document.getElementById('closeSettings');
const settingsBackChat = document.getElementById('settingsBackChat');
const settingsOpenReadme = document.getElementById('settingsOpenReadme');
const readmeModal = document.getElementById('readmeModal');
const readmeButton = document.getElementById('readmeButton');
const closeReadme = document.getElementById('closeReadme');
const readmeBackChat = document.getElementById('readmeBackChat');
const readmeOpenSettings = document.getElementById('readmeOpenSettings');
const readmeStatus = document.getElementById('readmeStatus');
const readmeContent = document.getElementById('readmeContent');
const startTourButton = document.getElementById('startTour');
const debugEnabled = document.getElementById('debugEnabled');
const refreshDebugButton = document.getElementById('refreshDebug');
const downloadDebugButton = document.getElementById('downloadDebug');
const clearDebugButton = document.getElementById('clearDebug');
const debugStatus = document.getElementById('debugStatus');
const debugPreview = document.getElementById('debugPreview');
const tourOverlay = document.getElementById('tourOverlay');
const tourStep = document.getElementById('tourStep');
const tourTitle = document.getElementById('tourTitle');
const tourBody = document.getElementById('tourBody');
const tourSkip = document.getElementById('tourSkip');
const tourBack = document.getElementById('tourBack');
const tourNext = document.getElementById('tourNext');
const stopServerButton = document.getElementById('stopServer');
const capabilityStatus = document.getElementById('capabilityStatus');
const capabilityInputs = {
  files: document.getElementById('cap-files'),
  web: document.getElementById('cap-web'),
  shell: document.getElementById('cap-shell'),
  system: document.getElementById('cap-system'),
};
const scanModelsButton = document.getElementById('scanModels');
const scanStatus = document.getElementById('scanStatus');
const providerStatus = document.getElementById('providerStatus');
const modelSelect = document.getElementById('modelSelect');
const modelDetails = document.getElementById('modelDetails');
const resourceWarnings = document.getElementById('resourceWarnings');
const loadModelButton = document.getElementById('loadModel');
const unloadModelButton = document.getElementById('unloadModel');
const loadStatus = document.getElementById('loadStatus');
const workspacePath = document.getElementById('workspacePath');
const saveWorkspaceButton = document.getElementById('saveWorkspace');
const workspaceStatus = document.getElementById('workspaceStatus');

const fields = {
  contextLength: document.getElementById('contextLength'),
  maxTokens: document.getElementById('maxTokens'),
  temperature: document.getElementById('temperature'),
  parallel: document.getElementById('parallel'),
  evalBatchSize: document.getElementById('evalBatchSize'),
  numExperts: document.getElementById('numExperts'),
  keepAliveMinutes: document.getElementById('keepAliveMinutes'),
  thinkMode: document.getElementById('thinkMode'),
  flashAttention: document.getElementById('flashAttention'),
  offloadKv: document.getElementById('offloadKv'),
  unloadOthers: document.getElementById('unloadOthers'),
};

let scanData = null;
let modelEntries = [];
let settingsInitialized = false;
let readmeLoaded = false;
let capabilitiesLoaded = false;
let workspaceLoaded = false;
let debugLoaded = false;
let tourIndex = 0;
let tourHighlight = null;

function escapeHtml(value) {
  return String(value)
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
    .replace(/'/g, '&#39;');
}

function renderInline(text) {
  const codePieces = [];
  const linkPieces = [];
  let working = String(text).replace(/`([^`\n]+)`/g, (match, code) => {
    codePieces.push(code);
    return '\u0000' + (codePieces.length - 1) + '\u0000';
  });
  working = working.replace(/\[([^\]]+)\]\((https?:\/\/[^\s)]+)\)/g, (match, label, url) => {
    linkPieces.push({label, url});
    return '\u0001' + (linkPieces.length - 1) + '\u0001';
  });
  working = escapeHtml(working);
  working = working.replace(/\*\*([^*]+)\*\*/g, '<strong>$1</strong>');
  working = working.replace(/__([^_]+)__/g, '<strong>$1</strong>');
  working = working.replace(/(^|[^*])\*([^*\n]+)\*/g, '$1<em>$2</em>');
  working = working.replace(/(^|[^_])_([^_\n]+)_/g, '$1<em>$2</em>');
  working = working.replace(/\u0001(\d+)\u0001/g, (match, index) => {
    const link = linkPieces[Number(index)] || {label: '', url: ''};
    return '<a href="' + escapeHtml(link.url) + '" target="_blank" rel="noreferrer">' + escapeHtml(link.label) + '</a>';
  });
  working = working.replace(/\u0000(\d+)\u0000/g, (match, index) => '<code>' + escapeHtml(codePieces[Number(index)] || '') + '</code>');
  return working;
}

function splitTableRow(line) {
  let text = line.trim();
  if (text.startsWith('|')) text = text.slice(1);
  if (text.endsWith('|')) text = text.slice(0, -1);
  return text.split('|').map((cell) => cell.trim());
}

function renderMarkdown(source) {
  const lines = String(source || '').replace(/\r\n/g, '\n').split('\n');
  const html = [];
  let paragraph = [];
  let listType = null;
  let inCode = false;
  let codeLines = [];

  function flushParagraph() {
    if (!paragraph.length) return;
    html.push('<p>' + paragraph.map(renderInline).join('<br>') + '</p>');
    paragraph = [];
  }
  function closeList() {
    if (!listType) return;
    html.push('</' + listType + '>');
    listType = null;
  }
  function flushCode() {
    html.push('<pre><code>' + escapeHtml(codeLines.join('\n')) + '</code></pre>');
    codeLines = [];
  }

  for (let index = 0; index < lines.length; index += 1) {
    const line = lines[index];
    const trimmed = line.trim();

    if (trimmed.startsWith('```')) {
      flushParagraph();
      closeList();
      if (inCode) {
        flushCode();
        inCode = false;
      } else {
        inCode = true;
        codeLines = [];
      }
      continue;
    }
    if (inCode) {
      codeLines.push(line);
      continue;
    }

    if (!trimmed) {
      flushParagraph();
      closeList();
      continue;
    }

    if (trimmed.includes('|') && index + 1 < lines.length && /^\s*\|?\s*:?-{3,}:?\s*(\|\s*:?-{3,}:?\s*)+\|?\s*$/.test(lines[index + 1])) {
      flushParagraph();
      closeList();
      const headers = splitTableRow(trimmed);
      index += 1;
      const rows = [];
      while (index + 1 < lines.length && lines[index + 1].trim().includes('|') && lines[index + 1].trim()) {
        index += 1;
        rows.push(splitTableRow(lines[index]));
      }
      let table = '<table><thead><tr>' + headers.map((cell) => '<th>' + renderInline(cell) + '</th>').join('') + '</tr></thead><tbody>';
      table += rows.map((row) => '<tr>' + row.map((cell) => '<td>' + renderInline(cell) + '</td>').join('') + '</tr>').join('');
      table += '</tbody></table>';
      html.push(table);
      continue;
    }

    const heading = /^(#{1,6})\s+(.+)$/.exec(trimmed);
    if (heading) {
      flushParagraph();
      closeList();
      const level = heading[1].length;
      html.push('<h' + level + '>' + renderInline(heading[2]) + '</h' + level + '>');
      continue;
    }

    if (/^(-{3,}|\*{3,}|_{3,})$/.test(trimmed)) {
      flushParagraph();
      closeList();
      html.push('<hr>');
      continue;
    }

    const unordered = /^[-*+]\s+(.+)$/.exec(trimmed);
    if (unordered) {
      flushParagraph();
      if (listType !== 'ul') {
        closeList();
        html.push('<ul>');
        listType = 'ul';
      }
      html.push('<li>' + renderInline(unordered[1]) + '</li>');
      continue;
    }

    const ordered = /^(\d+)[.)]\s+(.+)$/.exec(trimmed);
    if (ordered) {
      flushParagraph();
      if (listType !== 'ol') {
        closeList();
        const startNumber = Number(ordered[1]);
        html.push('<ol' + (startNumber !== 1 ? ' start="' + startNumber + '"' : '') + '>');
        listType = 'ol';
      }
      html.push('<li>' + renderInline(ordered[2]) + '</li>');
      continue;
    }

    if (/^>\s?/.test(trimmed)) {
      flushParagraph();
      closeList();
      html.push('<blockquote>' + renderInline(trimmed.replace(/^>\s?/, '')) + '</blockquote>');
      continue;
    }

    paragraph.push(line);
  }

  if (inCode) flushCode();
  flushParagraph();
  closeList();
  return html.join('\n');
}

function addMessage(kind, text) {
  const div = document.createElement('div');
  div.className = 'message ' + kind;
  if (kind === 'assistant') {
    const rendered = document.createElement('div');
    rendered.className = 'markdown-body';
    rendered.innerHTML = renderMarkdown(text || '(empty reply)');
    div.appendChild(rendered);
  } else {
    div.textContent = text;
  }
  chat.appendChild(div);
  chat.scrollTop = chat.scrollHeight;
  return div;
}

function addActivity(activity) {
  if (!activity || !activity.length) return;
  const details = document.createElement('details');
  details.className = 'message tools';
  const summary = document.createElement('summary');
  summary.textContent = activity.length + ' tool action' + (activity.length === 1 ? '' : 's');
  details.appendChild(summary);
  const pre = document.createElement('pre');
  pre.textContent = activity.map((item) =>
    '[' + item.round + '] ' + item.tool + '\narguments: ' + JSON.stringify(item.arguments, null, 2) +
    '\nresult: ' + item.result_preview
  ).join('\n\n');
  details.appendChild(pre);
  chat.appendChild(details);
  chat.scrollTop = chat.scrollHeight;
}

function addMarkdownPreviews(files) {
  if (!files || !files.length) return;
  for (const file of files) {
    const details = document.createElement('details');
    details.className = 'message markdown-file';
    details.open = true;
    const summary = document.createElement('summary');
    summary.textContent = 'Markdown preview: ' + file.path + (file.truncated ? ' (preview truncated)' : '');
    details.appendChild(summary);
    const body = document.createElement('div');
    body.className = 'markdown-body';
    body.innerHTML = renderMarkdown(file.content || '');
    details.appendChild(body);
    chat.appendChild(details);
  }
  chat.scrollTop = chat.scrollHeight;
}

async function postJson(url, payload) {
  const response = await fetch(url, {
    method: 'POST',
    headers: {'Content-Type': 'application/json'},
    body: JSON.stringify(payload || {})
  });
  const data = await response.json();
  if (!response.ok) throw new Error(data.error || 'Request failed');
  return data;
}

async function sendMessage(text) {
  addMessage('user', text);
  input.value = '';
  sendButton.disabled = true;
  statusBox.textContent = 'Thinking…';
  let finalStatus = '';
  try {
    const data = await postJson('/chat', {message: text});
    addActivity(data.activity);
    addMarkdownPreviews(data.markdown_previews);
    addMessage('assistant', data.reply || '(empty reply)');
    finalStatus = data.trace_id ? 'Trace ID: ' + data.trace_id : '';
  } catch (error) {
    addMessage('error', String(error.message || error));
  } finally {
    sendButton.disabled = false;
    statusBox.textContent = finalStatus;
    input.focus();
  }
}

form.addEventListener('submit', (event) => {
  event.preventDefault();
  const text = input.value.trim();
  if (text) sendMessage(text);
});

input.addEventListener('keydown', (event) => {
  if (event.key === 'Enter' && !event.shiftKey) {
    event.preventDefault();
    form.requestSubmit();
  }
});

document.getElementById('reset').addEventListener('click', async () => {
  await fetch('/reset', {method: 'POST'});
  chat.innerHTML = '';
  statusBox.textContent = '';
});

stopServerButton.addEventListener('click', async () => {
  stopServerButton.disabled = true;
  sendButton.disabled = true;
  input.disabled = true;
  statusBox.textContent = 'Stopping server…';
  try {
    await postJson('/api/server/stop', {});
    statusBox.textContent = 'Server stopped. You can close this tab.';
  } catch (error) {
    statusBox.textContent = 'Server is stopping or the connection was closed.';
  }
});

function formatBytes(value) {
  if (value === null || value === undefined || Number.isNaN(Number(value))) return 'unknown';
  let number = Number(value);
  for (const unit of ['B', 'KB', 'MB', 'GB', 'TB']) {
    if (number < 1024 || unit === 'TB') {
      return unit === 'B' ? Math.round(number) + ' B' : number.toFixed(1) + ' ' + unit;
    }
    number /= 1024;
  }
  return number.toFixed(1) + ' TB';
}

function updateActiveLine(active) {
  if (!active) return;
  const requestedContext = Number(active.settings.context_length || 0);
  const contextLabel = requestedContext ? String(requestedContext) : 'adaptive';
  activeModel.textContent = active.provider + ' / ' + active.model + ' / context ' + contextLabel;
}

async function loadHealth() {
  try {
    const response = await fetch('/health');
    const data = await response.json();
    updateActiveLine(data.active);
  } catch (error) {
    activeModel.textContent = 'health check failed';
  }
}

async function loadReadme() {
  if (readmeLoaded) return;
  readmeStatus.textContent = 'Loading README…';
  try {
    const response = await fetch('/api/readme');
    const data = await response.json();
    if (!response.ok) throw new Error(data.error || 'README request failed');
    readmeContent.innerHTML = renderMarkdown(data.content || '');
    readmeLoaded = true;
    readmeStatus.textContent = '';
  } catch (error) {
    readmeStatus.textContent = String(error.message || error);
  }
}

function showChat() {
  settingsModal.classList.add('hidden');
  readmeModal.classList.add('hidden');
  input.focus();
}

function openSettings() {
  readmeModal.classList.add('hidden');
  settingsModal.classList.remove('hidden');
  if (!scanData) scanModels();
  if (!capabilitiesLoaded) loadCapabilities();
  if (!workspaceLoaded) loadWorkspace();
}

function openReadme() {
  settingsModal.classList.add('hidden');
  readmeModal.classList.remove('hidden');
  loadReadme();
  loadDebugLog();
}

function formatDebugEntry(entry) {
  const stamp = [entry.timestamp, '#' + entry.sequence, entry.event, entry.trace_id].filter(Boolean).join('  ');
  return stamp + '\n' + JSON.stringify(entry.data || {}, null, 2);
}

async function loadDebugLog() {
  try {
    const response = await fetch('/api/agent/debug?limit=80');
    const data = await response.json();
    if (!response.ok) throw new Error(data.error || 'Could not load debug log');
    debugEnabled.checked = !!data.enabled;
    debugStatus.textContent = data.entry_count + ' events · ' + formatBytes(data.size_bytes) + ' · ' + data.path;
    debugPreview.textContent = data.entries && data.entries.length
      ? data.entries.map(formatDebugEntry).join('\n\n')
      : 'No workflow events recorded yet.';
    debugLoaded = true;
  } catch (error) {
    debugStatus.textContent = String(error.message || error);
  }
}

async function saveDebugEnabled() {
  debugEnabled.disabled = true;
  try {
    const data = await postJson('/api/agent/debug', {enabled: debugEnabled.checked});
    debugEnabled.checked = !!data.enabled;
    debugStatus.textContent = data.entry_count + ' events · ' + formatBytes(data.size_bytes) + ' · ' + data.path;
    debugPreview.textContent = data.entries && data.entries.length
      ? data.entries.map(formatDebugEntry).join('\n\n')
      : 'No workflow events recorded yet.';
  } catch (error) {
    debugStatus.textContent = String(error.message || error);
    await loadDebugLog();
  } finally {
    debugEnabled.disabled = false;
  }
}

async function downloadDebugLog() {
  const response = await fetch('/api/agent/debug?limit=100000');
  const data = await response.json();
  if (!response.ok) throw new Error(data.error || 'Could not load debug log');
  const text = (data.entries || []).map((entry) => JSON.stringify(entry)).join('\n') + '\n';
  const link = document.createElement('a');
  link.href = URL.createObjectURL(new Blob([text], {type: 'application/x-ndjson'}));
  link.download = 'local-llm-agent-workflow.jsonl';
  link.click();
  URL.revokeObjectURL(link.href);
}

async function clearDebugLog() {
  clearDebugButton.disabled = true;
  try {
    const data = await postJson('/api/agent/debug/clear', {});
    debugStatus.textContent = data.entry_count + ' events · ' + formatBytes(data.size_bytes) + ' · ' + data.path;
    debugPreview.textContent = data.entries && data.entries.length
      ? data.entries.map(formatDebugEntry).join('\n\n')
      : 'No workflow events recorded yet.';
  } catch (error) {
    debugStatus.textContent = String(error.message || error);
  } finally {
    clearDebugButton.disabled = false;
  }
}

const tourSteps = [
  {
    title: 'Welcome to Local LLM Agent',
    body: 'This tour covers the safe setup order: choose a local tool-ready model, set the agent workspace, choose capabilities, then chat. The app stays local and has no login.',
  },
  {
    title: 'Open settings',
    target: '#settingsButton',
    body: 'Open Settings / models before your first chat. Tool-ready models from LM Studio and Ollama appear here.',
  },
  {
    title: 'Scan providers',
    open: 'settings',
    target: '#scanModels',
    body: 'Use Update model list after installing or starting LM Studio or Ollama. The app only lists models that advertise tool-use support.',
  },
  {
    title: 'Choose a model',
    open: 'settings',
    target: '#modelSelect',
    body: 'Choose a tool-ready local model. Smaller models are usually safer on systems with limited memory or running simulators.',
  },
  {
    title: 'Choose a workspace',
    open: 'settings',
    target: '#workspacePath',
    body: 'Set the workspace where relative file paths and shell commands start. New projects should live here, not in the app source folder.',
  },
  {
    title: 'Choose capabilities',
    open: 'settings',
    target: '#capabilityList',
    body: 'Choose the powers the model may use. Coding is a good default; Maximum local control permits files, web, shell, and process tools.',
  },
  {
    title: 'Load the model',
    open: 'settings',
    target: '#loadModel',
    body: 'Load or apply the selected model. Context 0 adaptively chooses a smaller window for memory-heavy models; enter a positive value to override it. Resource warnings are advisory. Off is the recommended reasoning mode for agent use because some reasoning models otherwise leave the visible answer empty.',
  },
  {
    title: 'Start chatting',
    open: 'chat',
    target: '#input',
    body: 'Ask for specific tasks. For generated projects, mention the project folder inside your workspace when possible.',
  },
  {
    title: 'Shut down safely',
    open: 'chat',
    target: '#stopServer',
    body: 'Stop server shuts down the local agent backend. On macOS, Stop & Quit closes the native app too.',
  },
  {
    title: 'Debug only when needed',
    open: 'help',
    target: '#debugTitle',
    body: 'Enable the debug workflow log only when diagnosing a problem. It records prompts, model responses, tool calls, results, errors, timestamps, sequence numbers, and trace IDs locally.',
    done: 'Finish',
  },
];

function clearTourHighlight() {
  if (tourHighlight) tourHighlight.classList.remove('tour-highlight');
  tourHighlight = null;
}

function renderTourStep() {
  clearTourHighlight();
  const step = tourSteps[tourIndex];
  if (!step) return closeTour();
  if (step.open === 'settings') openSettings();
  if (step.open === 'chat') showChat();
  if (step.open === 'help') openReadme();
  const target = step.target ? document.querySelector(step.target) : null;
  if (target) {
    tourHighlight = target;
    target.classList.add('tour-highlight');
    target.scrollIntoView({block: 'center', inline: 'nearest', behavior: 'smooth'});
  }
  tourStep.textContent = 'Step ' + (tourIndex + 1) + ' of ' + tourSteps.length;
  tourTitle.textContent = step.title;
  tourBody.textContent = step.body;
  tourBack.disabled = tourIndex === 0;
  tourNext.textContent = step.done || 'Next';
  tourOverlay.classList.remove('hidden');
}

function openTour() {
  localStorage.setItem('localLLMAgentTourSeen', 'yes');
  tourIndex = 0;
  renderTourStep();
}

function closeTour() {
  clearTourHighlight();
  tourOverlay.classList.add('hidden');
  input.focus();
}

function providerSummary(provider) {
  if (provider.id === 'huggingface') {
    return provider.file_count + ' GGUF file' + (provider.file_count === 1 ? '' : 's') + ' in cache, ' + provider.total_file_size_label;
  }
  if (!provider.running) return provider.installed ? 'installed, not running' : 'not found';
  return 'running, ' + provider.models.length + ' tool-ready model' + (provider.models.length === 1 ? '' : 's') +
    (provider.skipped_models ? ', ' + provider.skipped_models + ' skipped' : '');
}

function renderProviders() {
  providerStatus.innerHTML = '';
  if (!scanData) return;
  for (const provider of scanData.providers) {
    const line = document.createElement('div');
    line.className = 'provider-line';
    const left = document.createElement('div');
    const title = document.createElement('strong');
    title.textContent = provider.name;
    left.appendChild(title);
    const meta = document.createElement('div');
    meta.className = 'provider-meta';
    meta.textContent = providerSummary(provider) + (provider.error ? ' — ' + provider.error : '');
    left.appendChild(meta);
    if (provider.note) {
      const note = document.createElement('div');
      note.className = 'provider-meta';
      note.textContent = provider.note;
      left.appendChild(note);
    }
    if (provider.id === 'huggingface' && provider.files && provider.files.length) {
      for (const file of provider.files) {
        const row = document.createElement('div');
        row.className = 'hf-file';
        const label = document.createElement('span');
        label.textContent = file.name + ' — ' + file.size_label + (file.imported_to_lmstudio ? ' — in LM Studio' : '');
        row.appendChild(label);
        const importButton = document.createElement('button');
        importButton.type = 'button';
        importButton.textContent = file.imported_to_lmstudio ? 'Already imported' : 'Import to LM Studio';
        importButton.disabled = !!file.imported_to_lmstudio;
        importButton.addEventListener('click', async () => {
          importButton.disabled = true;
          importButton.textContent = 'Importing…';
          scanStatus.textContent = 'Importing ' + file.name + '…';
          try {
            const result = await postJson('/api/providers/huggingface/import', {path: file.path});
            const message = result.already_imported ? 'Already imported into LM Studio' : 'Imported into LM Studio';
            await scanModels();
            scanStatus.textContent = message + '; model list updated';
          } catch (error) {
            scanStatus.textContent = String(error.message || error);
            importButton.disabled = false;
            importButton.textContent = 'Import to LM Studio';
          }
        });
        row.appendChild(importButton);
        left.appendChild(row);
      }
    }
    line.appendChild(left);
    if (provider.id === 'ollama' && provider.installed && !provider.running && provider.can_start) {
      const startButton = document.createElement('button');
      startButton.type = 'button';
      startButton.textContent = 'Start Ollama';
      startButton.addEventListener('click', async () => {
        startButton.disabled = true;
        startButton.textContent = 'Starting…';
        try {
          await postJson('/api/providers/ollama/start', {});
          await scanModels();
        } catch (error) {
          scanStatus.textContent = String(error.message || error);
        }
      });
      line.appendChild(startButton);
    }
    providerStatus.appendChild(line);
  }
}

function flattenModels() {
  modelEntries = [];
  if (!scanData) return;
  for (const provider of scanData.providers) {
    for (const model of provider.models || []) {
      modelEntries.push({provider: provider.id, key: model.key, model});
    }
  }
}

function applySettings(settings) {
  fields.contextLength.value = settings.context_length;
  fields.maxTokens.value = settings.max_tokens;
  fields.temperature.value = settings.temperature;
  fields.parallel.value = settings.parallel;
  fields.evalBatchSize.value = settings.eval_batch_size;
  fields.numExperts.value = settings.num_experts;
  fields.keepAliveMinutes.value = settings.keep_alive_minutes;
  if (settings.think === null || settings.think === undefined) fields.thinkMode.value = 'model';
  else if (settings.think === true) fields.thinkMode.value = 'true';
  else if (settings.think === false) fields.thinkMode.value = 'false';
  else fields.thinkMode.value = String(settings.think);
  fields.flashAttention.checked = !!settings.flash_attention;
  fields.offloadKv.checked = !!settings.offload_kv_cache_to_gpu;
  fields.unloadOthers.checked = !!settings.unload_others;
}

function applyCapabilities(capabilities) {
  Object.entries(capabilityInputs).forEach(([group, input]) => {
    input.checked = !!(capabilities && capabilities[group]);
  });
}

function collectCapabilities() {
  const capabilities = {};
  Object.entries(capabilityInputs).forEach(([group, input]) => {
    capabilities[group] = input.checked;
  });
  return capabilities;
}

async function loadCapabilities() {
  try {
    const response = await fetch('/api/agent/capabilities');
    const data = await response.json();
    if (!response.ok) throw new Error(data.error || 'Could not load capabilities');
    applyCapabilities(data.capabilities);
    capabilitiesLoaded = true;
    capabilityStatus.textContent = data.tool_count + ' tools enabled';
  } catch (error) {
    capabilityStatus.textContent = String(error.message || error);
  }
}

async function saveCapabilities(payload) {
  capabilityStatus.textContent = 'Applying capabilities…';
  try {
    const data = await postJson('/api/agent/capabilities', payload);
    applyCapabilities(data.capabilities);
    capabilityStatus.textContent = data.tool_count + ' tools enabled';
  } catch (error) {
    capabilityStatus.textContent = String(error.message || error);
    await loadCapabilities();
  }
}

async function loadWorkspace() {
  try {
    const response = await fetch('/api/agent/workspace');
    const data = await response.json();
    if (!response.ok) throw new Error(data.error || 'Could not load workspace');
    workspacePath.value = data.path;
    workspaceStatus.textContent = data.path;
    workspaceLoaded = true;
  } catch (error) {
    workspaceStatus.textContent = String(error.message || error);
  }
}

async function saveWorkspace() {
  workspaceStatus.textContent = 'Updating workspace…';
  saveWorkspaceButton.disabled = true;
  try {
    const data = await postJson('/api/agent/workspace', {path: workspacePath.value.trim()});
    workspacePath.value = data.path;
    workspaceStatus.textContent = data.path;
    workspaceLoaded = true;
  } catch (error) {
    workspaceStatus.textContent = String(error.message || error);
    await loadWorkspace();
  } finally {
    saveWorkspaceButton.disabled = false;
  }
}

function selectedEntry() {
  const index = Number(modelSelect.value);
  return Number.isInteger(index) ? modelEntries[index] : null;
}

function populateModelSelect() {
  const previous = modelSelect.value;
  flattenModels();
  modelSelect.innerHTML = '';
  if (!modelEntries.length) {
    const option = document.createElement('option');
    option.textContent = 'No tool-use-ready local models found';
    option.disabled = true;
    modelSelect.appendChild(option);
    return;
  }

  let activeIndex = -1;
  const groups = new Map();
  modelEntries.forEach((entry, index) => {
    if (!groups.has(entry.provider)) groups.set(entry.provider, []);
    groups.get(entry.provider).push({entry, index});
    const active = scanData.active;
    if (active && active.provider === entry.provider && active.model === entry.key) activeIndex = index;
  });

  for (const [provider, entries] of groups.entries()) {
    const group = document.createElement('optgroup');
    group.label = provider === 'lmstudio' ? 'LM Studio' : provider === 'ollama' ? 'Ollama' : provider;
    for (const {entry, index} of entries) {
      const option = document.createElement('option');
      option.value = String(index);
      const model = entry.model;
      option.textContent = model.name + ' — ' + (model.size_label || 'unknown size') + (model.loaded ? ' (loaded)' : '');
      group.appendChild(option);
    }
    modelSelect.appendChild(group);
  }

  if (previous && modelEntries[Number(previous)]) {
    modelSelect.value = previous;
  } else if (activeIndex >= 0) {
    modelSelect.value = String(activeIndex);
  } else {
    modelSelect.value = '0';
  }

  if (!settingsInitialized && scanData.active) {
    applySettings(scanData.active.settings);
    settingsInitialized = true;
  }
  updateModelPanel();
}

function updateProviderSpecificFields() {
  const entry = selectedEntry();
  const provider = entry ? entry.provider : 'lmstudio';
  document.querySelectorAll('.lmstudio-only').forEach((element) => {
    element.classList.toggle('hidden-by-provider', provider !== 'lmstudio');
  });
  document.querySelectorAll('.ollama-only').forEach((element) => {
    element.classList.toggle('hidden-by-provider', provider !== 'ollama');
  });
}

function numericField(field, fallback, allowZero = false) {
  const value = Number(field.value);
  if (!Number.isFinite(value)) return fallback;
  if (allowZero) return value >= 0 ? value : fallback;
  return value > 0 ? value : fallback;
}

function collectSettings() {
  return {
    context_length: numericField(fields.contextLength, 0, true),
    max_tokens: numericField(fields.maxTokens, 2048),
    temperature: Number(fields.temperature.value || 0.2),
    parallel: numericField(fields.parallel, 1),
    eval_batch_size: numericField(fields.evalBatchSize, 512),
    num_experts: Number(fields.numExperts.value || 0),
    keep_alive_minutes: numericField(fields.keepAliveMinutes, 30),
    think: fields.thinkMode.value === 'model' ? null : fields.thinkMode.value === 'true' ? true : fields.thinkMode.value === 'false' ? false : fields.thinkMode.value,
    flash_attention: fields.flashAttention.checked,
    offload_kv_cache_to_gpu: fields.offloadKv.checked,
    unload_others: fields.unloadOthers.checked,
  };
}

function addWarning(level, text) {
  const div = document.createElement('div');
  div.className = level === 'danger' ? 'danger' : 'warning';
  div.textContent = text;
  resourceWarnings.appendChild(div);
}

function updateWarnings() {
  resourceWarnings.innerHTML = '';
  const entry = selectedEntry();
  if (!entry || !scanData) return;
  const settings = collectSettings();
  const model = entry.model;
  const parallel = entry.provider === 'lmstudio' ? Math.max(1, settings.parallel) : 1;
  const effectiveContextLength = settings.context_length || model.recommended_context_length || 16384;
  let estimated = (model.size_bytes || 0) + effectiveContextLength * parallel * 32768 + (1024 ** 3);
  const total = scanData.system.memory_total_bytes;
  const available = scanData.system.memory_available_estimate_bytes;
  const otherLoaded = modelEntries.filter((item) =>
    item.model.loaded && !(item.provider === entry.provider && item.key === entry.key)
  );
  const otherLoadedBytes = otherLoaded.reduce((sum, item) => sum + (item.model.size_bytes || 0), 0);
  if (otherLoadedBytes) {
    if (settings.unload_others) {
      addWarning('warning', otherLoaded.length + ' other loaded local model' + (otherLoaded.length === 1 ? '' : 's') + ' using about ' + formatBytes(otherLoadedBytes) + ' will be unloaded when applying.');
    } else {
      estimated += otherLoadedBytes;
      addWarning('warning', otherLoaded.length + ' other loaded local model' + (otherLoaded.length === 1 ? '' : 's') + ' add about ' + formatBytes(otherLoadedBytes) + ' and are included in this estimate.');
    }
  }

  if (total) {
    const ratio = estimated / total;
    if (ratio >= 0.9) {
      addWarning('danger', 'Rough memory estimate is ' + formatBytes(estimated) + ', about ' + Math.round(ratio * 100) + '% of total RAM. This can severely overload the system.');
    } else if (ratio >= 0.7) {
      addWarning('warning', 'Rough memory estimate is ' + formatBytes(estimated) + ', about ' + Math.round(ratio * 100) + '% of total RAM.');
    }
  }
  if (available && estimated > available) {
    addWarning('warning', 'Estimate ' + formatBytes(estimated) + ' is above the currently available memory estimate ' + formatBytes(available) + '. Expect memory pressure or swapping.');
  }
  if (model.max_context_length && effectiveContextLength > model.max_context_length) {
    addWarning('warning', 'Context length ' + effectiveContextLength + ' exceeds the advertised maximum ' + model.max_context_length + '; the provider may reject or clamp it.');
  }
  if (settings.max_tokens > effectiveContextLength) {
    addWarning('warning', 'max output tokens is larger than context tokens.');
  }
  if (entry.provider === 'lmstudio' && settings.parallel > 1) {
    addWarning('warning', 'Parallel predictions above 1 multiply context/KV-cache pressure.');
  }
}

function updateModelPanel() {
  updateProviderSpecificFields();
  modelDetails.innerHTML = '';
  const entry = selectedEntry();
  if (!entry) return;
  const model = entry.model;
  const rows = [
    ['Provider', entry.provider],
    ['Model key', model.key],
    ['Size', (model.size_label || 'unknown') + (model.params ? ' / ' + model.params : '')],
    ['Architecture', [model.architecture, model.format, model.quantization].filter(Boolean).join(' / ') || 'unknown'],
    ['Advertised max context', model.max_context_length || 'unknown'],
    ['Adaptive context', model.recommended_context_length || 'unknown'],
    ['Loaded', model.loaded ? 'yes' : 'no'],
  ];
  if (model.loaded_context_length) rows.push(['Loaded context', model.loaded_context_length + (model.loaded_parallel ? ' / parallel ' + model.loaded_parallel : '')]);
  for (const [label, value] of rows) {
    const div = document.createElement('div');
    div.textContent = label + ': ' + value;
    modelDetails.appendChild(div);
  }
  updateWarnings();
}

async function scanModels() {
  scanModelsButton.disabled = true;
  scanStatus.textContent = 'Scanning local providers…';
  try {
    const response = await fetch('/api/models/scan');
    const data = await response.json();
    if (!response.ok) throw new Error(data.error || 'Scan failed');
    scanData = data;
    renderProviders();
    populateModelSelect();
    updateActiveLine(data.active);
    scanStatus.textContent = 'Updated ' + new Date().toLocaleTimeString();
  } catch (error) {
    scanStatus.textContent = String(error.message || error);
  } finally {
    scanModelsButton.disabled = false;
  }
}

modelSelect.addEventListener('change', updateModelPanel);
Object.values(fields).forEach((field) => {
  field.addEventListener('input', updateWarnings);
  field.addEventListener('change', updateWarnings);
});
Object.values(capabilityInputs).forEach((inputElement) => {
  inputElement.addEventListener('change', () => saveCapabilities({capabilities: collectCapabilities()}));
});
document.querySelectorAll('[data-preset]').forEach((button) => {
  button.addEventListener('click', () => saveCapabilities({preset: button.dataset.preset}));
});

settingsButton.addEventListener('click', openSettings);
settingsBackChat.addEventListener('click', showChat);
settingsOpenReadme.addEventListener('click', openReadme);
readmeButton.addEventListener('click', openReadme);
closeReadme.addEventListener('click', showChat);
readmeBackChat.addEventListener('click', showChat);
readmeOpenSettings.addEventListener('click', openSettings);
startTourButton.addEventListener('click', openTour);
debugEnabled.addEventListener('change', saveDebugEnabled);
refreshDebugButton.addEventListener('click', loadDebugLog);
downloadDebugButton.addEventListener('click', () => {
  downloadDebugLog().catch((error) => {
    debugStatus.textContent = String(error.message || error);
  });
});
clearDebugButton.addEventListener('click', clearDebugLog);
tourSkip.addEventListener('click', closeTour);
tourBack.addEventListener('click', () => {
  tourIndex = Math.max(0, tourIndex - 1);
  renderTourStep();
});
tourNext.addEventListener('click', () => {
  tourIndex += 1;
  renderTourStep();
});
closeSettings.addEventListener('click', showChat);
settingsModal.addEventListener('click', (event) => {
  if (event.target === settingsModal) showChat();
});
readmeModal.addEventListener('click', (event) => {
  if (event.target === readmeModal) showChat();
});
document.addEventListener('keydown', (event) => {
  if (event.key === 'Escape') {
    if (!tourOverlay.classList.contains('hidden')) closeTour();
    else showChat();
  }
});
scanModelsButton.addEventListener('click', scanModels);
saveWorkspaceButton.addEventListener('click', saveWorkspace);

loadModelButton.addEventListener('click', async () => {
  const entry = selectedEntry();
  if (!entry) {
    loadStatus.textContent = 'Choose a model first.';
    return;
  }
  loadModelButton.disabled = true;
  loadStatus.textContent = 'Loading ' + entry.key + '… this can take a while.';
  try {
    const result = await postJson('/api/model/load', {
      provider: entry.provider,
      model: entry.key,
      settings: collectSettings(),
    });
    const warningText = (result.warnings || []).map((warning) => warning.level.toUpperCase() + ': ' + warning.text).join('\n');
    loadStatus.textContent = 'Loaded ' + result.provider + ' / ' + result.model +
      (result.context_auto ? '\nAdaptive context: ' + result.effective_context_length + ' tokens' : '\nContext: ' + result.effective_context_length + ' tokens') +
      (result.unloaded && result.unloaded.length ? '\nUnloaded: ' + result.unloaded.join(', ') : '') +
      (result.conversation_reset ? '\nChat history was reset for the new model.' : '') +
      (warningText ? '\n' + warningText : '\nNo resource warnings.');
    updateActiveLine(result.active);
    await scanModels();
  } catch (error) {
    loadStatus.textContent = String(error.message || error);
  } finally {
    loadModelButton.disabled = false;
  }
});

unloadModelButton.addEventListener('click', async () => {
  unloadModelButton.disabled = true;
  loadStatus.textContent = 'Unloading active model…';
  try {
    const result = await postJson('/api/model/unload', {});
    loadStatus.textContent = 'Unloaded: ' + (result.unloaded || []).join(', ');
    await scanModels();
  } catch (error) {
    loadStatus.textContent = String(error.message || error);
  } finally {
    unloadModelButton.disabled = false;
  }
});

loadHealth();
if (!localStorage.getItem('localLLMAgentTourSeen')) {
  setTimeout(openTour, 600);
}
