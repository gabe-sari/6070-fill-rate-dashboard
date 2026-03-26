import sys
sys.stdout.reconfigure(encoding='utf-8')
with open('templates/dashboard.html', encoding='utf-8') as f:
    lines = list(f)
print(f'Total lines: {len(lines)}')
for i, line in enumerate(lines, 1):
    s = line.strip()
    if 'function build' in s or 'const COLS' in s or 'const html' in s or 'let sortCol' in s or '// ' in s[:6]:
        tag = ''
        if 'function build' in s: tag = '<-- FUNC'
        if 'const html'  in s: tag = '<-- ASSEMBLE'
        if 'const COLS'  in s: tag = '<-- COLS'
        if 'let sortCol' in s: tag = '<-- SORT STATE'
        print(f'{i:4}: {s[:75]}  {tag}')
