#!/usr/bin/env python3
# Copyright The OpenTelemetry Authors
# SPDX-License-Identifier: Apache-2.0

# Prints the compose services whose images are affected by the changes between
# two commits, so CI can rebuild only those and pull the rest from the registry.
# A service is affected when a changed file is its Dockerfile or something the
# Dockerfile copies in, or when its compose build config (args, dockerfile,
# target, ...) differs between the two commits.
#
# Usage: changed_images.py BASE HEAD -f compose.yaml [-f compose.full.yaml ...]

import argparse
import json
import os
import re
import shlex
import subprocess
import sys
import tempfile

# Matches a COPY or ADD instruction and captures everything after the keyword.
COPY_RE = re.compile(r'^\s*(?:COPY|ADD)\s+(.*)$', re.IGNORECASE)
# Splits leading --flag or --flag=value options from the rest of the arguments.
FLAGS_RE = re.compile(r'^((?:--\S+\s+)*)(.*)$')
GLOBAL_PATHS = ['.dockerignore']


def run(args, cwd=None):
    return subprocess.run(args, cwd=cwd, check=True, capture_output=True, text=True).stdout


def build_configs(compose_files, cwd):
    open(os.path.join(cwd, '.env.override'), 'a').close()
    cmd = shlex.split(os.environ.get('DOCKER_COMPOSE_CMD', 'docker compose'))
    cmd += ['--env-file', '.env', '--env-file', '.env.override']
    for f in compose_files:
        cmd += ['-f', f]
    cmd += ['config', '--no-path-resolution', '--format', 'json']
    services = json.loads(run(cmd, cwd=cwd))['services']
    configs = {}
    for name, service in services.items():
        build = service.get('build')
        if build:
            build.pop('cache_from', None)
            configs[name] = build
    return configs


def normalize(path):
    path = re.sub(r'^(\./|/)+', '', path)
    for i, ch in enumerate(path):
        if ch in '*?[$':
            return path[:i]
    return path


def dockerfile_inputs(dockerfile):
    with open(dockerfile) as f:
        text = f.read().replace('\\\n', ' ')
    inputs = [normalize(dockerfile)]
    for line in text.splitlines():
        match = COPY_RE.match(line)
        if not match:
            continue
        flags, rest = FLAGS_RE.match(match.group(1).strip()).groups()
        if '--from' in flags:
            continue
        parts = json.loads(rest) if rest.startswith('[') else shlex.split(rest)
        inputs += [normalize(src) for src in parts[:-1] if '://' not in src]
    return inputs


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('base')
    parser.add_argument('head')
    parser.add_argument('-f', dest='compose_files', action='append', required=True)
    args = parser.parse_args()

    merge_base = run(['git', 'merge-base', args.base, args.head]).strip()
    changed = run(['git', 'diff', '--name-only', merge_base, args.head]).split()

    head_configs = build_configs(args.compose_files, os.getcwd())
    with tempfile.TemporaryDirectory() as tmp:
        base_dir = os.path.join(tmp, 'base')
        run(['git', 'worktree', 'add', '--detach', base_dir, merge_base])
        try:
            base_configs = build_configs(args.compose_files, base_dir)
        except subprocess.CalledProcessError as e:
            print(f'Could not read base compose config, rebuilding all: {e.stderr}', file=sys.stderr)
            base_configs = {}
        finally:
            run(['git', 'worktree', 'remove', '--force', base_dir])

    global_change = any(path in GLOBAL_PATHS for path in changed)
    affected = []
    for name, build in sorted(head_configs.items()):
        dockerfile = os.path.join(build.get('context', '.'), build['dockerfile'])
        inputs = dockerfile_inputs(dockerfile)
        if (
            global_change
            or base_configs.get(name) != build
            or any(path.startswith(prefix) for path in changed for prefix in inputs)
        ):
            affected.append(name)

    print(' '.join(affected))


if __name__ == '__main__':
    main()
