/* AIWA site interactions: theme toggle, 1-click copy, and DIY Lego Configurator */
(function () {
  const root = document.documentElement;
  const saved = localStorage.getItem('aiwa-theme');
  if (saved === 'dark' || saved === 'light') {
    root.setAttribute('data-theme', saved);
  }

  const body = document.body;
  const copiedLabel = (body && body.dataset.copiedLabel) || 'Copied';
  const copyFallbackLabel = (body && body.dataset.copyFallbackLabel) || 'Select text';
  const ccOnLabel = (body && body.dataset.ccOn) || 'CC: ON';
  const ccOffLabel = (body && body.dataset.ccOff) || 'CC: OFF';

  const themeBtn = document.getElementById('theme-toggle');
  if (themeBtn) {
    const labelLight = themeBtn.dataset.labelLight || 'Paper [Light]';
    const labelDark = themeBtn.dataset.labelDark || 'Terminal [Dark]';
    const syncLabel = () => {
      const dark = root.getAttribute('data-theme') === 'dark';
      themeBtn.textContent = dark ? labelLight : labelDark;
    };
    syncLabel();
    themeBtn.addEventListener('click', () => {
      const next = root.getAttribute('data-theme') === 'dark' ? 'light' : 'dark';
      root.setAttribute('data-theme', next);
      localStorage.setItem('aiwa-theme', next);
      syncLabel();
    });
  }

  // Copy buttons
  document.querySelectorAll('[data-copy-target]').forEach((btn) => {
    btn.addEventListener('click', async () => {
      const target = document.getElementById(btn.getAttribute('data-copy-target'));
      if (!target) return;
      try {
        await navigator.clipboard.writeText(target.innerText.trim());
        const old = btn.textContent;
        btn.textContent = copiedLabel;
        setTimeout(() => { btn.textContent = old; }, 1600);
      } catch (_) {
        btn.textContent = copyFallbackLabel;
      }
    });
  });

  // Install OS Method Tabs
  const installTabs = document.querySelectorAll('[data-install-tab]');
  const installPanes = document.querySelectorAll('[data-install-pane]');
  if (installTabs.length && installPanes.length) {
    installTabs.forEach((tab) => {
      tab.addEventListener('click', () => {
        const key = tab.getAttribute('data-install-tab');
        installTabs.forEach((t) => {
          const active = t === tab;
          t.classList.toggle('is-active', active);
          t.setAttribute('aria-selected', active ? 'true' : 'false');
        });
        installPanes.forEach((pane) => {
          const match = pane.getAttribute('data-install-pane') === key;
          pane.classList.toggle('is-active', match);
          pane.hidden = !match;
        });
      });
    });
  }

  // Video Demo Tabs
  const demoTabs = document.querySelectorAll('[data-demo-tab]');
  const demoPanes = document.querySelectorAll('[data-demo-pane]');
  if (demoTabs.length && demoPanes.length) {
    demoTabs.forEach((tab) => {
      tab.addEventListener('click', () => {
        const key = tab.getAttribute('data-demo-tab');
        demoTabs.forEach((t) => {
          const active = t === tab;
          t.classList.toggle('is-active', active);
          t.setAttribute('aria-selected', active ? 'true' : 'false');
        });
        demoPanes.forEach((pane) => {
          const match = pane.getAttribute('data-demo-pane') === key;
          pane.classList.toggle('is-active', match);
          pane.hidden = !match;
          if (!match) {
            const vid = pane.querySelector('video');
            if (vid && !vid.paused) vid.pause();
          }
        });
      });
    });
  }

  // Toggleable 6-language WebVTT Subtitles (CC ON / OFF + EN/RU/DE/ZH/ES/FR)
  const demoVideos = document.querySelectorAll('#demos video');
  const ccButtons = document.querySelectorAll('[data-cc-toggle]');
  const ccSelects = document.querySelectorAll('[data-cc-lang]');
  if (demoVideos.length && ccButtons.length) {
    const SUPPORTED_CC = ['en', 'ru', 'de', 'zh', 'es', 'fr'];
    const pageLocale = (body && body.dataset.locale) || 'en';
    const savedLang = localStorage.getItem('aiwa-cc-lang');
    let ccLang = SUPPORTED_CC.includes(savedLang)
      ? savedLang
      : (SUPPORTED_CC.includes(pageLocale) ? pageLocale : 'en');
    let ccEnabled = localStorage.getItem('aiwa-cc') !== 'off';
    let syncingCC = false;

    const syncVideoTracks = (vid) => {
      vid.classList.toggle('cc-off', !ccEnabled);
      if (!vid.textTracks || !vid.textTracks.length) return;
      for (let i = 0; i < vid.textTracks.length; i += 1) {
        const track = vid.textTracks[i];
        const lang = (track.language || '').toLowerCase().split('-')[0];
        const shouldShow = ccEnabled && lang === ccLang;
        track.mode = shouldShow ? 'showing' : 'disabled';
      }
    };

    const syncUI = () => {
      ccButtons.forEach((btn) => {
        btn.classList.toggle('is-on', ccEnabled);
        btn.setAttribute('aria-pressed', ccEnabled ? 'true' : 'false');
        btn.textContent = ccEnabled ? ccOnLabel : ccOffLabel;
      });
      ccSelects.forEach((sel) => {
        sel.value = ccLang;
        sel.disabled = !ccEnabled;
      });
    };

    const applyCC = (enabled, lang) => {
      ccEnabled = Boolean(enabled);
      if (lang && SUPPORTED_CC.includes(lang)) {
        ccLang = lang;
        localStorage.setItem('aiwa-cc-lang', ccLang);
      }
      localStorage.setItem('aiwa-cc', ccEnabled ? 'on' : 'off');
      syncingCC = true;
      try {
        demoVideos.forEach(syncVideoTracks);
        syncUI();
      } finally {
        setTimeout(() => { syncingCC = false; }, 60);
      }
    };

    demoVideos.forEach((vid) => {
      ['loadedmetadata', 'loadeddata', 'play'].forEach((evName) => {
        vid.addEventListener(evName, () => {
          syncingCC = true;
          try {
            syncVideoTracks(vid);
          } finally {
            setTimeout(() => { syncingCC = false; }, 60);
          }
        });
      });

      if (vid.textTracks && vid.textTracks.addEventListener) {
        vid.textTracks.addEventListener('change', () => {
          if (syncingCC) return;
          const pane = vid.closest('[data-demo-pane]');
          if (pane && pane.hidden) return;
          const showingTrack = Array.from(vid.textTracks).find((t) => t.mode === 'showing');
          if (showingTrack) {
            const nextLang = (showingTrack.language || '').toLowerCase().split('-')[0];
            applyCC(true, SUPPORTED_CC.includes(nextLang) ? nextLang : ccLang);
          } else if (ccEnabled) {
            applyCC(false);
          }
        });
      }
    });

    ccButtons.forEach((btn) => {
      btn.addEventListener('click', () => applyCC(!ccEnabled));
    });
    ccSelects.forEach((sel) => {
      sel.addEventListener('change', () => applyCC(true, sel.value));
    });
    // Also re-enforce CC state whenever the user switches demo tabs
    demoTabs.forEach((tab) => {
      tab.addEventListener('click', () => applyCC(ccEnabled));
    });

    applyCC(ccEnabled, ccLang);
  }

  // Zero-backend Community Feedback / Feature Request Composer
  const ideaForm = document.getElementById('idea-form');
  if (ideaForm) {
    ideaForm.addEventListener('submit', (ev) => {
      ev.preventDefault();
      const kind = (document.getElementById('idea-kind') || {}).value || 'idea';
      const title = ((document.getElementById('idea-title') || {}).value || '').trim();
      const body = ((document.getElementById('idea-body') || {}).value || '').trim();
      const base = 'https://github.com/lozhechkin/aiw';
      let url = base + '/discussions/new?category=ideas';
      const params = new URLSearchParams();
      if (title) params.set('title', title);
      if (body) params.set('body', body);
      if (kind === 'bug') {
        params.set('template', 'bug_report.yml');
        url = base + '/issues/new?' + params.toString();
      } else if (kind === 'feature') {
        params.set('template', 'feature_request.yml');
        url = base + '/issues/new?' + params.toString();
      } else {
        params.set('category', kind === 'question' ? 'q-a' : 'ideas');
        url = base + '/discussions/new?' + params.toString();
      }
      window.open(url, '_blank', 'noopener,noreferrer');
    });
  }

  // Interactive DIY Lego Configurator
  const legoOutput = document.getElementById('lego-commands');
  const legoTree = document.getElementById('lego-tree');
  const legoChecks = document.querySelectorAll('.lego-toggle');
  if (!legoOutput || !legoChecks.length) return;

  let legoI18n = {};
  const legoI18nEl = document.getElementById('aiwa-i18n-lego');
  if (legoI18nEl) {
    try {
      legoI18n = JSON.parse(legoI18nEl.textContent || '{}');
    } catch (_) {
      legoI18n = {};
    }
  }
  const t = (key, fallback) => (typeof legoI18n[key] === 'string' && legoI18n[key] ? legoI18n[key] : fallback);

  const MODULES = {
    'llm-router': {
      dir: 'modules/llm-router/',
      cmd: [
        t('mod_llm_router', '# Validate declarative LLM pool ($0 local Ollama + subscriptions)'),
        'python3 modules/llm-router/llm_router.py validate --pool modules/llm-router/llm-pool.example.yaml',
        'python3 modules/llm-router/llm_router.py plan --pool modules/llm-router/llm-pool.example.yaml --quotas-json modules/llm-router/quotas.example.json --profile aiwa-fast'
      ]
    },
    'finops-registry': {
      dir: 'modules/finops-registry/',
      cmd: [
        t('mod_finops_registry', '# Audit source-cited AI pricing & monthly/annual TCO'),
        'python3 modules/finops-registry/registry_check.py check modules/finops-registry/limits-registry.example.yaml',
        'python3 modules/finops-registry/registry_check.py tco modules/finops-registry/tco-registry.example.yaml'
      ]
    },
    'second-brain-wiki': {
      dir: 'modules/second-brain-wiki/',
      cmd: [
        t('mod_second_brain_wiki', '# Initialize Second Brain Wiki + generate fail-closed agent context slice'),
        'python3 modules/second-brain-wiki/wiki_tool.py init ~/aiwa-wiki',
        'python3 modules/second-brain-wiki/wiki_tool.py build ~/aiwa-wiki && python3 modules/second-brain-wiki/wiki_tool.py check ~/aiwa-wiki',
        'python3 modules/second-brain-wiki/wiki_tool.py slice ~/aiwa-wiki --max-sensitivity personal'
      ]
    },
    'telegram-inbox-worker': {
      dir: 'modules/telegram-inbox-worker/',
      cmd: [
        t('mod_telegram_inbox_worker', '# Test & deploy Telegram text/voice capture Worker (Cloudflare Workers Free)'),
        'cd modules/telegram-inbox-worker && npm ci --ignore-scripts && npm test'
      ]
    },
    'github-mcp-proxy': {
      dir: 'modules/github-mcp-proxy/',
      cmd: [
        t('mod_github_mcp_proxy', '# Test & deploy OAuth 2.1 + PKCE scoped GitHub MCP proxy (Cloudflare Workers Free)'),
        'cd modules/github-mcp-proxy && npm ci --ignore-scripts && npm run typecheck && npm test'
      ]
    },
    'sync-and-factory': {
      dir: 'modules/sync-and-factory/',
      cmd: [
        t('mod_sync_and_factory', '# Bundle & verify the portable aiwa-build Software Factory skill'),
        'python3 aiworkspace.py skills-bundle --skill-dir modules/sync-and-factory/skills/aiwa-build --output /tmp/aiwa-build-bundle --revision v1.0.0 --json',
        'python3 aiworkspace.py skills-verify --bundle /tmp/aiwa-build-bundle --json'
      ]
    }
  };

  function renderLego() {
    const selected = Array.from(legoChecks)
      .filter((el) => el.checked)
      .map((el) => el.value);

    const lines = [
      t('clone_header', '# 1. Clone AIWA Core (MIT, pure Python 3.9+ stdlib, zero external deps)'),
      'git clone https://github.com/lozhechkin/aiw.git && cd aiw',
      'python3 aiworkspace.py setup ~/AIWorkspace demo',
      'python3 aiworkspace.py check ~/AIWorkspace'
    ];
    const tree = [
      '~/AIWorkspace/',
      '├── AGENTS.md           # ' + t('tree_agents', 'Shared rules for Claude, ChatGPT, Gemini, Antigravity'),
      '├── 00 Inbox/           # ' + t('tree_inbox', 'Incoming text & voice captures'),
      '├── 10 Projects/demo/   # ' + t('tree_project', 'PROJECT.md, TASKS.md, HANDOFF.md'),
      '├── 90 Archive/         # ' + t('tree_archive', 'Snapshot & handoff history'),
      '└── 99 System/          # ' + t('tree_system', 'ACTIVE_PROJECT pointer')
    ];

    selected.forEach((key) => {
      const m = MODULES[key];
      if (!m) return;
      lines.push('', ...m.cmd);
      tree.push('+ ' + m.dir);
    });

    legoOutput.textContent = lines.join('\n');
    if (legoTree) legoTree.textContent = tree.join('\n');
  }

  legoChecks.forEach((el) => el.addEventListener('change', renderLego));
  renderLego();
})();
