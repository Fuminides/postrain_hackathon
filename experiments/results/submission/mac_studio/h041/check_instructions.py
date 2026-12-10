"""H041: check that a built trajectories part holds none of the user's global instructions (the kit's scan cannot see them).

    python -I check_instructions.py DIR

Counts, in every .jsonl under DIR:
- `Contents of ... (user's private global instructions ...)` headers not followed by a `[removed: ...]` placeholder;
- `attachment.files[]` entries of type `User` whose content is not a `[removed: ...]` placeholder.
Prints the counts and the first record references (file, line), never the text; exits 1 if either count is above 0.
"""
import json
import os
import re
import sys

HDR = re.compile(r"Contents of [^\n]* \(user's private global instructions[^\n]*\n(?!\[removed: )")


def main(root):
    hdr, att, refs = 0, 0, []
    for dp, _, fs in os.walk(root):
        for fn in fs:
            if not fn.endswith('.jsonl'):
                continue
            p = os.path.join(dp, fn)
            for ln, line in enumerate(open(p, errors='ignore'), 1):
                try:
                    e = json.loads(line)
                except ValueError:
                    continue
                n = 0
                stack = [e]
                while stack:
                    x = stack.pop()
                    if isinstance(x, dict):
                        stack.extend(x.values())
                    elif isinstance(x, list):
                        stack.extend(x)
                    elif isinstance(x, str) and "user's private global instructions" in x:
                        n += len(HDR.findall(x))
                a = e.get('attachment') if isinstance(e, dict) else None
                m = sum(1 for f in (a.get('files') or []) if isinstance(a, dict) and isinstance(f, dict)
                        and f.get('type') == 'User' and f.get('content')
                        and not str(f['content']).startswith('[removed: ')) if isinstance(a, dict) else 0
                hdr, att = hdr + n, att + m
                if (n or m) and len(refs) < 10:
                    refs.append(f'{os.path.relpath(p, root)}:{ln}')
    print(json.dumps({'headers_with_content': hdr, 'user_attachment_files_with_content': att, 'first_records': refs}))
    raise SystemExit(1 if hdr or att else 0)


if __name__ == '__main__':
    main(sys.argv[1])
