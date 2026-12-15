#!/usr/bin/env python3
"""List Claude Code's cached gateway model names and IDs without making a request."""
import json
import os
from pathlib import Path


def cached_models():
    url = os.environ.get('ANTHROPIC_BASE_URL')
    discovery = os.environ.get('CLAUDE_CODE_ENABLE_GATEWAY_MODEL_DISCOVERY', '').lower()
    if not url or discovery not in ('1', 'true', 'yes', 'on'):
        return []

    root = Path(os.environ.get('CLAUDE_CONFIG_DIR') or Path.home() / '.claude')
    try:
        cache = json.loads((root / 'cache' / 'gateway-models.json').read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return []

    # Different gateways can share the same cache file and reuse each other's model IDs.
    if not isinstance(cache, dict) or cache.get('baseUrl') != url:
        return []
    models = cache.get('models')
    return models if isinstance(models, list) else []


def main():
    pairs = []
    for model in cached_models():
        if not isinstance(model, dict):
            continue
        model_id = model.get('id')
        if not isinstance(model_id, str) or not model_id.strip():
            continue
        name = model.get('display_name')
        pairs.append({'display_name': name if isinstance(name, str) else None, 'id': model_id})

    if not pairs:
        print('No matching gateway cache entries. Check the current Claude Code /model list.')
    for pair in pairs:
        print(json.dumps(pair))


if __name__ == '__main__':
    main()
