# AIWA 60-Second Local Quick Start — Charmbracelet VHS tape
Output dist/01-quickstart.mp4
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

Type "# 1. Bootstrap a local AIWA workspace (zero external Python deps)"
Enter
Sleep 500ms
Type "python3 aiworkspace.py setup $DEMO_DIR/AIWorkspace demo"
Enter
Sleep 1500ms

Type "# 2. Save a verified handoff from Chat A (e.g. Claude / Antigravity)"
Enter
Sleep 500ms
Type "python3 aiworkspace.py close $DEMO_DIR/AIWorkspace demo --task 'Draft architecture' --task-owner 'me' --task-status 'Done' --result 'Spec verified' --evidence '10 Projects/demo/TASKS.md' --next-action 'Review in Chat B (ChatGPT or Ollama)'"
Enter
Sleep 1800ms

Type "# 3. Resume from the exact verified state in another model"
Enter
Sleep 500ms
Type "python3 aiworkspace.py start $DEMO_DIR/AIWorkspace demo"
Enter
Sleep 2500ms

Type "python3 aiworkspace.py check $DEMO_DIR/AIWorkspace"
Enter
Sleep 2s
