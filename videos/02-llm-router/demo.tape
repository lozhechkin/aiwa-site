# AIWA Dynamic & Local LLM Router — Charmbracelet VHS tape
Output dist/02-llm-router.mp4
Set Shell "bash"
Set FontFamily "IBM Plex Mono"
Set FontSize 18
Set Width 1280
Set Height 720
Set Padding 28
Set Theme "GruvboxDark"
Set TypingSpeed 40ms

Hide
Type "export DEMO_DIR=$(mktemp -d) && cd $DEMO_DIR"
Enter
Type "git clone --depth 1 https://github.com/lozhechkin/aiw.git && cd aiw && clear"
Enter
Sleep 2s
Show

Type "# 1. Validate declarative LLM pool ($0 local Ollama + prepaid subscriptions)"
Enter
Type "python3 modules/llm-router/llm_router.py validate --pool modules/llm-router/llm-pool.example.yaml"
Enter
Sleep 1500ms

Type "# 2. Fast profile -> routes to $0 local Ollama, skips paused node-b"
Enter
Type "python3 modules/llm-router/llm_router.py plan --pool modules/llm-router/llm-pool.example.yaml --quotas-json modules/llm-router/quotas.example.json --profile aiwa-fast"
Enter
Sleep 2200ms

Type "# 3. Secret sensitivity -> fails closed (never routed to any model)"
Enter
Type "python3 modules/llm-router/llm_router.py plan --pool modules/llm-router/llm-pool.example.yaml --sensitivity secret"
Enter
Sleep 2500ms
