#!/usr/bin/env python3
"""Find literal evidence in explicitly supplied UTF-8 files; no semantic claims."""
from pathlib import Path
import argparse
import hashlib
import json
import sys


def search_files(files, terms, context=1, max_results=40, ignore_case=False):
    if not files:
        raise ValueError('at least one explicit file is required')
    if not terms or any(not isinstance(term, str) or not term.strip() for term in terms):
        raise ValueError('terms must be nonblank strings')
    if type(context) is not int or context < 0:
        raise ValueError('context must be a nonnegative integer')
    if type(max_results) is not int or max_results < 1:
        raise ValueError('max_results must be a positive integer')
    terms = list(dict.fromkeys(terms))
    needles = [term.casefold() if ignore_case else term for term in terms]
    searched, matches, errors, seen = [], [], [], set()
    total_matches = 0
    for item in files:
        path = Path(item).expanduser()
        try:
            path = path.resolve()
            if str(path) in seen:
                continue
            seen.add(str(path))
            if not path.is_file():
                raise ValueError('not a regular file')
            data = path.read_bytes()
            source = data.decode('utf-8')
        except (OSError, ValueError, RuntimeError) as exc:
            errors.append({'path': str(path), 'error': str(exc)})
            continue
        lines = source.splitlines(keepends=True)
        searched.append({'path': str(path), 'sha256': hashlib.sha256(data).hexdigest(),
                         'lines': len(lines), 'encoding': 'UTF-8'})
        hits = {}
        for index, line in enumerate(lines):
            haystack = line.casefold() if ignore_case else line
            found = [term for term, needle in zip(terms, needles) if needle in haystack]
            if found:
                hits[index] = found
        windows = []
        for index in hits:
            start, end = max(0, index - context), min(len(lines), index + context + 1)
            if windows and start <= windows[-1][1]:
                windows[-1][1] = max(windows[-1][1], end)
            else:
                windows.append([start, end])
        total_matches += len(windows)
        for start, end in windows:
            if len(matches) >= max_results:
                break
            matched_lines = [index + 1 for index in hits if start <= index < end]
            found_terms = {term for index in hits if start <= index < end for term in hits[index]}
            matches.append({'path': str(path), 'line_start': start + 1, 'line_end': end,
                            'matched_lines': matched_lines,
                            'matched_terms': [term for term in terms if term in found_terms],
                            'quote': ''.join(lines[start:end])})
    status = 'PARTIAL_READ' if errors else ('MATCHES_FOUND' if total_matches else 'NO_LITERAL_MATCH')
    return {'status': status, 'query_terms': terms, 'ignore_case': bool(ignore_case),
            'searched_files': searched, 'matches': matches,
            'total_matches': total_matches, 'returned_matches': len(matches),
            'truncated': len(matches) < total_matches, 'errors': errors,
            'semantic_review': 'NOT_RUN'}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('files', nargs='+', type=Path)
    parser.add_argument('--term', action='append', required=True)
    parser.add_argument('--context', type=int, default=1)
    parser.add_argument('--max-results', type=int, default=40)
    parser.add_argument('--ignore-case', action='store_true')
    args = parser.parse_args()
    try:
        result = search_files(args.files, args.term, args.context, args.max_results, args.ignore_case)
    except ValueError as exc:
        parser.error(str(exc))
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 2 if result['errors'] else 0


if __name__ == '__main__':
    sys.exit(main())
