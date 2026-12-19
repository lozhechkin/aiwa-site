/* AIWA site interactions: theme toggle, 1-click copy, and DIY Lego Configurator */
(function () {
  const root = document.documentElement;
  const saved = localStorage.getItem('aiwa-theme');
  if (saved === 'dark' || saved === 'light') {
    root.setAttribute('data-theme', saved);
  }

  const themeBtn = document.getElementById('theme-toggle');
  if (themeBtn) {
    const syncLabel = () => {
      const dark = root.getAttribute('data-theme') === 'dark';
      themeBtn.textContent = dark ? 'Paper [Light]' : 'Terminal [Dark]';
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
        btn.textContent = 'Copied';
        setTimeout(() => { btn.textContent = old; }, 1600);
      } catch (_) {
        btn.textContent = 'Select text';
      }
    });
  });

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

  // Interactive DIY Lego Configurator
  const legoOutput = document.getElementById('lego-commands');
  const legoTree = document.getElementById('lego-tree');
  const legoChecks = document.querySelectorAll('.lego-toggle');
  if (!legoOutput || !legoChecks.length) return;

  const MODULES = {
    'llm-router': {
      dir: 'modules/llm-router/',
      cmd: [
        '# Validate declarative LLM pool ($0 local Ollama + subscriptions)',
        'python3 modules/llm-router/llm_router.py validate --pool modules/llm-router/llm-pool.example.yaml',
        'python3 modules/llm-router/llm_router.py plan --pool modules/llm-router/llm-pool.example.yaml --quotas-json modules/llm-router/quotas.example.json --profile aiwa-fast'
      ]
    },
    'finops-registry': {
      dir: 'modules/finops-registry/',
      cmd: [
        '# Audit source-cited AI pricing & monthly/annual TCO',
        'python3 modules/finops-registry/registry_check.py check modules/finops-registry/limits-registry.example.yaml',
        'python3 modules/finops-registry/registry_check.py tco modules/finops-registry/tco-registry.example.yaml'
      ]
    },
    'second-brain-wiki': {
      dir: 'modules/second-brain-wiki/',
      cmd: [
        '# Initialize Second Brain Wiki + generate fail-closed agent context slice',
        'python3 modules/second-brain-wiki/wiki_tool.py init ~/aiwa-wiki',
        'python3 modules/second-brain-wiki/wiki_tool.py build ~/aiwa-wiki && python3 modules/second-brain-wiki/wiki_tool.py check ~/aiwa-wiki',
        'python3 modules/second-brain-wiki/wiki_tool.py slice ~/aiwa-wiki --max-sensitivity personal'
      ]
    },
    'telegram-inbox-worker': {
      dir: 'modules/telegram-inbox-worker/',
      cmd: [
        '# Test & deploy Telegram text/voice capture Worker (Cloudflare Workers Free)',
        'cd modules/telegram-inbox-worker && npm ci --ignore-scripts && npm test'
      ]
    },
    'github-mcp-proxy': {
      dir: 'modules/github-mcp-proxy/',
      cmd: [
        '# Test & deploy OAuth 2.1 + PKCE scoped GitHub MCP proxy (Cloudflare Workers Free)',
        'cd modules/github-mcp-proxy && npm ci --ignore-scripts && npm run typecheck && npm test'
      ]
    },
    'sync-and-factory': {
      dir: 'modules/sync-and-factory/',
      cmd: [
        '# Bundle & verify the portable aiwa-build Software Factory skill',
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
      '# 1. Clone AIWA Core (MIT, pure Python 3.9+ stdlib, zero external deps)',
      'git clone https://github.com/lozhechkin/aiw.git && cd aiw',
      'python3 aiworkspace.py setup ~/AIWorkspace demo',
      'python3 aiworkspace.py check ~/AIWorkspace'
    ];
    const tree = [
      '~/AIWorkspace/',
      '├── AGENTS.md           # Shared rules for Claude, ChatGPT, Gemini, Antigravity',
      '├── 00 Inbox/           # Incoming text & voice captures',
      '├── 10 Projects/demo/   # PROJECT.md, TASKS.md, HANDOFF.md',
      '├── 90 Archive/         # Snapshot & handoff history',
      '└── 99 System/          # ACTIVE_PROJECT pointer'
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
