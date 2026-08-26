#!/bin/sh
set -eu

mkdir -p /root/.pi/agent /tmp/lenny-agent
cat > /root/.pi/agent/models.json <<EOF
{
  "providers": {
    "ollama": {
      "baseUrl": "${OLLAMA_BASE_URL:-http://ollama:11434}/v1",
      "api": "openai-completions",
      "apiKey": "ollama",
      "compat": {
        "supportsDeveloperRole": false,
        "supportsReasoningEffort": false
      },
      "models": [
        {
          "id": "${LLM_MODEL:-qwen2.5:3b}",
          "name": "Local Ollama",
          "reasoning": false,
          "input": ["text"],
          "contextWindow": 32768,
          "maxTokens": 8192,
          "cost": {"input": 0, "output": 0, "cacheRead": 0, "cacheWrite": 0}
        }
      ]
    }
  }
}
EOF

exec "$@"
