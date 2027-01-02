/* AIWA site interactions: theme toggle, 1-click copy, walkthrough, scenarios, 2-mode Builder, Roadmap filters */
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

  // Mobile collapsible header navigation (iPhone / compact viewports)
  const menuBtn = document.querySelector('[data-menu-toggle]');
  const headerNav = document.querySelector('.site-header .nav');
  if (menuBtn && headerNav) {
    const labelOpen = menuBtn.dataset.labelOpen || 'Menu';
    const labelClose = menuBtn.dataset.labelClose || 'Close';
    const setOpen = (open) => {
      headerNav.classList.toggle('is-open', open);
      menuBtn.setAttribute('aria-expanded', open ? 'true' : 'false');
      menuBtn.textContent = open ? labelClose : labelOpen;
    };
    menuBtn.addEventListener('click', () => {
      setOpen(!headerNav.classList.contains('is-open'));
    });
    headerNav.querySelectorAll('a').forEach((link) => {
      link.addEventListener('click', () => setOpen(false));
    });
  }

  // Copy buttons
  document.querySelectorAll('[data-copy-target]').forEach((btn) => {
    btn.addEventListener('click', async () => {
      const target = document.getElementById(btn.getAttribute('data-copy-target'));
      if (!target) return;
      try {
        await navigator.clipboard.writeText((target.innerText || target.textContent || '').trim());
        const old = btn.textContent;
        btn.textContent = copiedLabel;
        setTimeout(() => { btn.textContent = old; }, 1600);
      } catch (_) {
        btn.textContent = copyFallbackLabel;
      }
    });
  });

  // Shareable URL copy buttons (e.g. Stack Builder ?preset= / ?mods= deep-links)
  document.querySelectorAll('[data-copy-share-link]').forEach((btn) => {
    btn.addEventListener('click', async () => {
      const old = btn.textContent;
      const urlText = window.location.href;
      let copied = false;
      try {
        if (navigator.clipboard && navigator.clipboard.writeText) {
          await navigator.clipboard.writeText(urlText);
          copied = true;
        }
      } catch (_) {
        copied = false;
      }
      if (!copied) {
        try {
          const ta = document.createElement('textarea');
          ta.value = urlText;
          ta.setAttribute('readonly', '');
          ta.style.position = 'fixed';
          ta.style.opacity = '0';
          document.body.appendChild(ta);
          ta.select();
          copied = document.execCommand('copy');
          document.body.removeChild(ta);
        } catch (_) {
          copied = false;
        }
      }
      btn.textContent = copied ? copiedLabel : 'URL updated';
      setTimeout(() => { btn.textContent = old; }, 1600);
    });
  });

  // Hero 4-Step Interactive Handoff Walkthrough
  const wtTabs = document.querySelectorAll('[data-wt-step]');
  const wtPanes = document.querySelectorAll('[data-wt-pane]');
  const wtPlayBtn = document.querySelector('[data-wt-play]');
  if (wtTabs.length && wtPanes.length) {
    let wtIndex = 0;
    let wtTimer = null;

    const showWtStep = (idx) => {
      wtIndex = idx % wtTabs.length;
      wtTabs.forEach((tab, i) => {
        const active = i === wtIndex;
        tab.classList.toggle('is-active', active);
        tab.setAttribute('aria-selected', active ? 'true' : 'false');
      });
      wtPanes.forEach((pane, i) => {
        const active = i === wtIndex;
        pane.classList.toggle('is-active', active);
        pane.hidden = !active;
      });
    };

    const stopWtTimer = () => {
      if (wtTimer) {
        clearInterval(wtTimer);
        wtTimer = null;
      }
      if (wtPlayBtn) {
        wtPlayBtn.classList.remove('is-playing');
        wtPlayBtn.textContent = wtPlayBtn.dataset.labelPlay || 'Play demo';
      }
    };

    wtTabs.forEach((tab, i) => {
      tab.addEventListener('click', () => {
        stopWtTimer();
        showWtStep(i);
      });
    });

    if (wtPlayBtn) {
      wtPlayBtn.addEventListener('click', () => {
        if (wtTimer) {
          stopWtTimer();
          return;
        }
        wtPlayBtn.classList.add('is-playing');
        wtPlayBtn.textContent = wtPlayBtn.dataset.labelPause || 'Pause';
        showWtStep(wtIndex + 1);
        wtTimer = setInterval(() => {
          showWtStep(wtIndex + 1);
        }, 3800);
      });
    }
  }

  // Central "What do you want to do?" Scenario Selector
  const scenarioBtns = document.querySelectorAll('[data-scenario-btn]');
  const scenarioPanes = document.querySelectorAll('[data-scenario-pane]');
  if (scenarioBtns.length && scenarioPanes.length) {
    scenarioBtns.forEach((btn) => {
      btn.addEventListener('click', () => {
        const key = btn.getAttribute('data-scenario-btn');
        scenarioBtns.forEach((b) => {
          const active = b === btn;
          b.classList.toggle('is-active', active);
          b.setAttribute('aria-selected', active ? 'true' : 'false');
        });
        scenarioPanes.forEach((pane) => {
          const match = pane.getAttribute('data-scenario-pane') === key;
          pane.classList.toggle('is-active', match);
          pane.hidden = !match;
        });
      });
    });
  }

  // Roadmap Interactive Horizon & Founder Filters
  const roadmapFilters = document.querySelectorAll('[data-roadmap-filter]');
  const roadmapCards = document.querySelectorAll('.roadmap-card');
  if (roadmapFilters.length && roadmapCards.length) {
    roadmapFilters.forEach((btn) => {
      btn.addEventListener('click', () => {
        const mode = btn.getAttribute('data-roadmap-filter');
        roadmapFilters.forEach((b) => b.classList.toggle('is-active', b === btn));
        roadmapCards.forEach((card) => {
          const horizon = card.getAttribute('data-horizon');
          const founder = card.getAttribute('data-founder') === 'true';
          let show = true;
          if (mode === 'founder') {
            show = founder;
          } else if (mode && mode !== 'all') {
            show = horizon === mode;
          }
          card.hidden = !show;
        });
      });
    });
  }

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
          const vid = pane.querySelector('video');
          if (!match) {
            if (vid && !vid.paused) vid.pause();
          } else if (vid && vid.readyState === 0) {
            vid.preload = 'metadata';
            vid.load();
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
      const bodyText = ((document.getElementById('idea-body') || {}).value || '').trim();
      const base = 'https://github.com/lozhechkin/aiw';
      let url = base + '/discussions/new?category=ideas';
      const params = new URLSearchParams();
      if (title) params.set('title', title);
      if (bodyText) params.set('body', bodyText);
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

  // Interactive Agent Deployment Prompt Builder (/agent/ across all 6 locales)
  const agentOut = document.getElementById('agent-deploy-prompt');
  const agentRoot = document.getElementById('agent-workspace-path');
  const agentSlug = document.getElementById('agent-project-slug');
  const agentSync = document.getElementById('agent-sync-mode');
  const agentMods = document.querySelectorAll('.agent-mod-toggle');
  if (agentOut && agentRoot && agentSlug && agentSync) {
    let agentI18n = {};
    const agentI18nEl = document.getElementById('aiwa-i18n-agent');
    if (agentI18nEl) {
      try {
        agentI18n = JSON.parse(agentI18nEl.textContent || '{}');
      } catch (_) {
        agentI18n = {};
      }
    }
    const ta = (k, fb) => (typeof agentI18n[k] === 'string' && agentI18n[k] ? agentI18n[k] : fb);
    const renderAgentPrompt = () => {
      const ws = (agentRoot.value || '~/AIWorkspace').trim() || '~/AIWorkspace';
      const slug = (agentSlug.value || 'first-project').trim() || 'first-project';
      const sync = agentSync.value || 'local';
      const selected = Array.from(agentMods).filter((el) => el.checked).map((el) => el.value);
      const modsText = selected.length ? selected.join(', ') : ta('mods_none', 'core CLI only (no optional modules yet)');
      const lines = [
        ta('p_intro', 'Install and configure AIWA v1.1.0 (https://github.com/lozhechkin/aiw) following https://aiwa.build/llms-full.txt.'),
        '',
        ta('p_params', 'Target configuration:'),
        '- ' + ta('p_ws', 'Workspace folder') + ': ' + ws,
        '- ' + ta('p_proj', 'First project slug') + ': ' + slug,
        '- ' + ta('p_sync', 'Sync backend') + ': ' + sync,
        '- ' + ta('p_mods', 'Optional Lego modules') + ': ' + modsText,
        '',
        ta('p_rules', 'Mandatory safety rules:'),
        '1. ' + ta('p_r1', 'Keep Git clones strictly OUTSIDE any cloud-synced folder (Drive, iCloud, Syncthing, Dropbox).'),
        '2. ' + ta('p_r2', 'Run read-only preflight checks first (python3 >= 3.9, git, aiworkspace.py doctor). Never delete or overwrite existing files.'),
        '3. ' + ta('p_r3', 'Install zero-dependency CLI (python3 -m pip install --no-deps .), initialize with aiwa setup, and verify with aiwa doctor --root <workspace> --hints and aiwa check <workspace>.'),
        '4. ' + ta('p_r4', 'Validate selected optional modules via dry-run/offline tests first, then report created paths and next steps.')
      ];
      agentOut.textContent = lines.join('\n');
    };
    [agentRoot, agentSlug, agentSync].forEach((el) => el.addEventListener('input', renderAgentPrompt));
    agentSync.addEventListener('change', renderAgentPrompt);
    agentMods.forEach((el) => el.addEventListener('change', renderAgentPrompt));
    renderAgentPrompt();
  }

  // Two-Mode Modular Stack Builder (By Scenario Starter Kits + By Component Custom Lego)
  const legoOutput = document.getElementById('lego-commands');
  const legoTree = document.getElementById('lego-tree');
  const legoAgentPrompt = document.getElementById('lego-agent-prompt');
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
  let presetsMap = {};
  const presetsEl = document.getElementById('aiwa-builder-presets');
  if (presetsEl) {
    try {
      presetsMap = JSON.parse(presetsEl.textContent || '{}');
    } catch (_) {
      presetsMap = {};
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
        t('mod_finops_registry', '# Audit source-cited AI pricing, monthly/annual TCO & AI Subscription Manager demo'),
        'python3 modules/finops-registry/registry_check.py check modules/finops-registry/limits-registry.example.yaml',
        'python3 modules/finops-registry/registry_check.py tco modules/finops-registry/tco-registry.example.yaml',
        'python3 modules/finops-registry/sub_manager.py demo'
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
    },
    'vault-and-secrets-guard': {
      dir: 'modules/vault-and-secrets-guard/',
      cmd: [
        '# Run read-only .env/Git secrets audit & sanitized search staging offline demo (Beta)',
        'python3 modules/vault-and-secrets-guard/vault_guard.py demo'
      ]
    },
    'personal-chief-of-staff': {
      dir: 'modules/personal-chief-of-staff/',
      cmd: [
        '# Run Personal AI Chief of Staff offline demo (GTD, Commitments Radar, Meeting Briefs — Beta)',
        'python3 modules/personal-chief-of-staff/chief_of_staff.py demo'
      ]
    },
    'voice-to-action': {
      dir: 'modules/voice-to-action/',
      cmd: [
        '# Run Voice to Action offline demo (0600 ledger, A/B/C triage, read-only fact-check — Beta)',
        'python3 modules/voice-to-action/voice_to_action.py demo'
      ]
    }
  };

  let activePresetId = 'portable-ai-memory';

  function renderLego() {
    const selected = Array.from(legoChecks)
      .filter((el) => el.checked)
      .map((el) => el.value);
    const presetForExtras = activePresetId && presetsMap[activePresetId] ? presetsMap[activePresetId] : null;
    if (presetForExtras && Array.isArray(presetForExtras.modules)) {
      presetForExtras.modules.forEach((m) => {
        if (MODULES[m] && !selected.includes(m)) selected.push(m);
      });
    }

    const lines = [
      t('clone_header', '# 1. Clone AIWA Core (MIT, pure Python 3.9+ stdlib, zero external deps)'),
      'git clone https://github.com/lozhechkin/aiw.git && cd aiw',
      'python3 -m pip install --no-deps .',
      'aiwa setup ~/AIWorkspace demo',
      'aiwa doctor --root ~/AIWorkspace --hints && aiwa check ~/AIWorkspace'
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

    if (legoAgentPrompt) {
      const modsList = selected.length
        ? selected.map((m) => 'modules/' + m).join(', ')
        : t('bp_none', 'AIWA Core only (no optional modules yet)');
      const presetObj = activePresetId && presetsMap[activePresetId] ? presetsMap[activePresetId] : null;
      const presetLine = presetObj
        ? ('- ' + t('bp_kit', 'Starter kit') + ': ' + presetObj.name)
        : ('- ' + t('bp_kit', 'Starter kit') + ': ' + t('bp_custom', 'Custom modular stack'));
      const upcomingLine = (presetObj && presetObj.upcoming && presetObj.upcoming.length)
        ? ('- ' + t('bp_up', 'Planned roadmap extensions (not yet shipped)') + ': ' + presetObj.upcoming.join(', '))
        : null;
      const promptLines = [
        t('bp_intro', 'Install and verify AIWA (https://github.com/lozhechkin/aiw) following https://aiwa.build/llms-full.txt and https://aiwa.build/catalog/modules.json.'),
        '',
        t('bp_sel', 'Selected configuration:'),
        presetLine,
        '- ' + t('bp_core', 'Core: aiwa-core (required, zero deps)'),
        '- ' + t('bp_opt', 'Optional modules to validate offline') + ': ' + modsList
      ];
      if (upcomingLine) promptLines.push(upcomingLine);
      promptLines.push(
        '',
        t('bp_rules', 'Safety invariants:'),
        '1. ' + t('bp_r1', 'Keep Git clones strictly outside cloud-synced folders (Drive, iCloud, Syncthing, Dropbox).'),
        '2. ' + t('bp_r2', 'Run read-only preflight checks first (python3 >= 3.9, git, aiworkspace.py doctor). Never delete or overwrite existing files.'),
        '3. ' + t('bp_r3', 'Install Core (python3 -m pip install --no-deps .), initialize ~/AIWorkspace with project "demo", and verify with aiwa doctor --root ~/AIWorkspace --hints and aiwa check ~/AIWorkspace.'),
        '4. ' + t('bp_r4', 'Validate only the selected available modules offline/dry-run and summarize created paths and next steps.')
      );
      legoAgentPrompt.textContent = promptLines.join('\n');
    }
  }

  // Mode tabs: By Scenario (6 Starter Kits) vs By Component (Custom Lego)
  const modeTabs = document.querySelectorAll('[data-builder-mode]');
  const modePanels = document.querySelectorAll('[data-builder-panel]');
  const presetBtns = document.querySelectorAll('[data-preset-id]');

  const switchBuilderMode = (mode) => {
    modeTabs.forEach((tab) => {
      const active = tab.getAttribute('data-builder-mode') === mode;
      tab.classList.toggle('is-active', active);
      tab.setAttribute('aria-selected', active ? 'true' : 'false');
    });
    modePanels.forEach((panel) => {
      const match = panel.getAttribute('data-builder-panel') === mode;
      panel.hidden = !match;
    });
  };

  const syncStackUrl = () => {
    if (!window.history || !window.history.replaceState) return;
    const url = new URL(window.location.href);
    if (activePresetId && presetsMap[activePresetId]) {
      url.searchParams.delete('mods');
      url.searchParams.set('preset', activePresetId);
    } else {
      url.searchParams.delete('preset');
      const selected = Array.from(legoChecks)
        .filter((el) => el.checked && MODULES[el.value])
        .map((el) => el.value);
      url.searchParams.set('mods', selected.length ? selected.join(',') : 'core');
    }
    url.hash = '#lego';
    window.history.replaceState(null, '', url.pathname + url.search + url.hash);
  };

  const applyPreset = (presetId, updateUrl = false) => {
    const preset = presetsMap[presetId];
    if (!preset) return;
    activePresetId = presetId;
    presetBtns.forEach((b) => {
      b.classList.toggle('is-active', b.getAttribute('data-preset-id') === presetId);
    });
    const wanted = new Set(preset.modules || []);
    legoChecks.forEach((cb) => {
      cb.checked = wanted.has(cb.value);
    });
    renderLego();
    if (updateUrl) syncStackUrl();
  };

  modeTabs.forEach((tab) => {
    tab.addEventListener('click', () => {
      switchBuilderMode(tab.getAttribute('data-builder-mode'));
    });
  });

  presetBtns.forEach((btn) => {
    btn.addEventListener('click', () => {
      applyPreset(btn.getAttribute('data-preset-id'), true);
      if (window.innerWidth <= 920) {
        const outCol = document.getElementById('lego-output-col');
        if (outCol && outCol.scrollIntoView) {
          outCol.scrollIntoView({ behavior: 'smooth', block: 'start' });
        }
      }
    });
  });

  legoChecks.forEach((el) => {
    el.addEventListener('change', () => {
      activePresetId = null;
      presetBtns.forEach((b) => b.classList.remove('is-active'));
      renderLego();
      syncStackUrl();
    });
  });

  // Scenario -> Builder deep link ("Load in Stack Builder")
  document.querySelectorAll('[data-load-preset]').forEach((btn) => {
    btn.addEventListener('click', () => {
      const presetId = btn.getAttribute('data-load-preset');
      switchBuilderMode('scenario');
      applyPreset(presetId, true);
      const legoEl = document.getElementById('lego');
      if (legoEl && legoEl.scrollIntoView) {
        legoEl.scrollIntoView({ behavior: 'smooth', block: 'start' });
      }
    });
  });

  // Initialize Builder cleanly from URL ?mods=... or ?preset=... or default ("Portable AI Memory")
  const initParams = new URLSearchParams(window.location.search);
  const requestedMods = initParams.get('mods');
  const requestedPreset = initParams.get('preset');
  if (requestedMods !== null) {
    const wantedMods = new Set(
      requestedMods
        .split(',')
        .map((s) => s.trim())
        .filter((s) => s && s !== 'core' && Boolean(MODULES[s]))
    );
    activePresetId = null;
    presetBtns.forEach((b) => b.classList.remove('is-active'));
    legoChecks.forEach((cb) => {
      cb.checked = wantedMods.has(cb.value);
    });
    switchBuilderMode('component');
    renderLego();
  } else if (requestedPreset && presetsMap[requestedPreset]) {
    applyPreset(requestedPreset, false);
  } else if (presetsMap['portable-ai-memory']) {
    applyPreset('portable-ai-memory', false);
  } else {
    renderLego();
  }
})();
