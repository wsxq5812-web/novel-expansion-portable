"""Render fictional message text locally; no sending, network calls, or host API."""
from pathlib import Path
import argparse
import html
import json
import re
import uuid

ROOT = Path(__file__).resolve().parents[1]


def validate(data):
    if not isinstance(data, dict) or set(data) - {'viewer', 'participants', 'label', 'messages'}:
        raise ValueError('invalid message conversation fields')
    viewer = data.get('viewer')
    people = data.get('participants')
    messages = data.get('messages')
    if not isinstance(viewer, str) or not isinstance(people, dict) or viewer not in people:
        raise ValueError('viewer must be a known participant')
    if not all(isinstance(k, str) and k and isinstance(v, str) and v.strip() for k, v in people.items()):
        raise ValueError('participant names must be nonempty strings')
    if not isinstance(data.get('label', '문자 대화'), str):
        raise ValueError('label must be text')
    if not isinstance(messages, list) or not messages:
        raise ValueError('messages must be a nonempty list')
    for message in messages:
        if not isinstance(message, dict) or set(message) - {'sender', 'text', 'timestamp', 'read_state', 'status'}:
            raise ValueError('invalid message fields')
        if not isinstance(message.get('sender'), str) or message['sender'] not in people:
            raise ValueError('message sender must be a known participant')
        if not isinstance(message.get('text'), str) or not message['text'].strip():
            raise ValueError('message text must be nonempty')
        status = message.get('status', 'sent')
        if status not in ('sent', 'draft'):
            raise ValueError('status must be sent or draft')
        if status == 'draft' and (message['sender'] != viewer or 'read_state' in message):
            raise ValueError('a draft belongs to the viewer and cannot be marked read')
        for key in ('timestamp', 'read_state'):
            if key in message and (not isinstance(message[key], str) or not message[key].strip()):
                raise ValueError(key + ' must be a nonempty source-provided string')
    return data


def details(data, message):
    outgoing = message['sender'] == data['viewer']
    state = '미전송' if message.get('status') == 'draft' else ('보낸 문자' if outgoing else '받은 문자')
    return outgoing, data['participants'][message['sender']], state


def render_html(data):
    validate(data)
    rows = []
    for message in data['messages']:
        outgoing, sender, state = details(data, message)
        direction = 'nm-outgoing' if outgoing else 'nm-incoming'
        meta = html.escape(sender + ' · ' + state)
        text = html.escape(message['text'])
        extras = [message[k] for k in ('timestamp', 'read_state') if k in message]
        extra_html = '<div class="nm-state">' + html.escape(' · '.join(extras)) + '</div>' if extras else ''
        rows.append(f'    <li class="nm-item {direction}"><div class="nm-meta">{meta}</div><p class="nm-bubble">{text}</p>{extra_html}</li>')
    values = {
        'ROOT_ID': 'ne-messages-' + uuid.uuid4().hex,
        'THREAD_LABEL': html.escape(data.get('label', '문자 대화')),
        'MESSAGES': '\n'.join(rows),
    }
    template = (ROOT / 'assets/message-bubbles.html').read_text(encoding='utf-8')
    return re.sub(r'@@(ROOT_ID|THREAD_LABEL|MESSAGES)@@', lambda m: values[m.group(1)], template)


def render_document(data):
    """Render an independent page; embedded fragments inherit their host theme."""
    fragment = render_html(data)
    title = html.escape(data.get('label', '문자 대화'))
    return (f'<!doctype html>\n<html lang="ko"><head><meta charset="utf-8">\n'
            '<meta name="viewport" content="width=device-width, initial-scale=1">\n'
            f'<title>{title}</title>\n'
            '<style>html { color-scheme: light dark; } '
            'body { margin: 0; padding: 16px; background: Canvas; color: CanvasText; } '
            'main { max-width: 760px; margin: 0 auto; }</style>\n'
            f'</head><body><main>{fragment}</main></body></html>\n')


def markdown_escape(value):
    return re.sub(r'([\\`*_{}\[\]()#+.!|>~-])', r'\\\1', html.escape(value, quote=False))


def render_markdown(data):
    validate(data)
    blocks = []
    for message in data['messages']:
        _, sender, state = details(data, message)
        extra = [message[k] for k in ('timestamp', 'read_state') if k in message]
        title = ' · '.join([sender, state] + extra)
        lines = message['text'].split('\n')
        body = '\n'.join('> ' + markdown_escape(line) + ('  ' if line and i < len(lines)-1 else '') for i, line in enumerate(lines))
        blocks.append('**' + markdown_escape(title) + '**\n\n' + body)
    return '\n\n'.join(blocks) + '\n'


def main():
    parser = argparse.ArgumentParser(description='소설 속 문자 대화 표시')
    parser.add_argument('input', type=Path)
    parser.add_argument('--output', required=True, type=Path)
    parser.add_argument('--format', choices=('html', 'document', 'markdown'), default='html')
    args = parser.parse_args()
    data = json.loads(args.input.read_text(encoding='utf-8'))
    renderers = {'html': render_html, 'document': render_document, 'markdown': render_markdown}
    output = renderers[args.format](data)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open('x', encoding='utf-8') as file:
        file.write(output)
    print(args.output.resolve())


if __name__ == '__main__':
    main()
