#!/usr/bin/env bash
# PropGUNE - One-shot workstation setup
# Run inside WSL Ubuntu:  bash setup.sh
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
VENV_DIR="$SCRIPT_DIR/.venv"
MODELS=("qwen2.5:14b" "llama3.1:8b")
OPTIONAL_MODELS=("qwen2.5:32b")

echo ""
echo "==============================="
echo "  PropGUNE Workstation Setup"
echo "==============================="
echo ""

# ── 1. System packages (if missing) ──────────────────────────────────────
if ! command -v python3 &>/dev/null; then
    echo "[INSTALL] Installing python3 ..."
    sudo apt-get update -qq && sudo apt-get install -y -qq python3 python3-pip python3-venv
fi

# Make sure venv module is available (Ubuntu splits it out)
if ! python3 -c "import venv" &>/dev/null; then
    echo "[INSTALL] Installing python3-venv ..."
    sudo apt-get update -qq && sudo apt-get install -y -qq python3-venv
fi

# ── 2. Ollama ─────────────────────────────────────────────────────────────
if command -v ollama &>/dev/null; then
    echo "[OK] Ollama already installed: $(ollama --version 2>&1 || true)"
else
    echo "[INSTALL] Installing Ollama ..."
    curl -fsSL https://ollama.com/install.sh | sh
    echo "[OK] Ollama installed"
fi

# Start the service if it isn't answering
if ! curl -sf http://localhost:11434/api/tags &>/dev/null; then
    echo "[START] Starting Ollama service ..."
    nohup ollama serve &>/dev/null &
    # Wait up to 15 seconds for it to be ready
    for i in $(seq 1 15); do
        sleep 1
        if curl -sf http://localhost:11434/api/tags &>/dev/null; then
            break
        fi
    done
    if curl -sf http://localhost:11434/api/tags &>/dev/null; then
        echo "[OK] Ollama service running"
    else
        echo "[WARN] Ollama did not start within 15s. Run 'ollama serve' manually."
    fi
else
    echo "[OK] Ollama service already running"
fi

# ── 3. Pull models ───────────────────────────────────────────────────────
for model in "${MODELS[@]}"; do
    echo ""
    echo "[PULL] $model (this may take several minutes) ..."
    ollama pull "$model"
    echo "[OK] $model ready"
done

for model in "${OPTIONAL_MODELS[@]}"; do
    echo ""
    read -rp "[OPTIONAL] Pull $model? Large; will use CPU offload at inference. (y/N) " ans
    if [[ "${ans:-N}" =~ ^[Yy]$ ]]; then
        echo "[PULL] $model ..."
        ollama pull "$model"
        echo "[OK] $model ready"
    else
        echo "[SKIP] $model  (pull later with: ollama pull $model)"
    fi
done

# ── 4. Python virtual environment ─────────────────────────────────────────
echo ""
echo "[PYTHON] Setting up virtual environment ..."
if [ ! -d "$VENV_DIR" ]; then
    python3 -m venv "$VENV_DIR"
    echo "[OK] Created $VENV_DIR"
else
    echo "[OK] $VENV_DIR already exists"
fi

# shellcheck disable=SC1091
source "$VENV_DIR/bin/activate"
pip install --upgrade pip -q
pip install -r "$SCRIPT_DIR/requirements.txt" -q
echo "[OK] Python dependencies installed"

# ── 5. Smoke test ─────────────────────────────────────────────────────────
echo ""
echo "[TEST] Running smoke test ..."
python "$SCRIPT_DIR/run.py" smoke-test

echo ""
echo "==============================="
echo "  Setup complete!"
echo "==============================="
echo ""
echo "  Activate env:   source .venv/bin/activate"
echo "  Smoke test:     python run.py smoke-test"
echo "  Edit proposal:  python run.py edit -i proposal.md -c 'your changes'"
echo "  Try the demo:   python run.py edit -i examples/demo_proposal.md \\"
echo "                    -c 'Strengthen innovation claims. Reduce word count by 10%.'"
echo ""
