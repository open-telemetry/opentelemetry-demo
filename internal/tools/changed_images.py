#!/usr/bin/env python3
# Copyright The OpenTelemetry Authors
# SPDX-License-Identifier: Apache-2.0

# Prints the compose services whose images would differ between two commits, so
# CI can rebuild only those and pull the rest from the registry. A service is
# affected when a changed file is its Dockerfile or something the Dockerfile
# copies in, or when its compose build config (args, dockerfile, target, ...)
# differs between the two commits.
#
# With --registry, each service is compared against the commit its image in
# the registry was built from, read from the image's build provenance. Services
# whose image or provenance can't be read are always reported. --pins writes
# IMAGE=REPO@DIGEST for every service that isn't reported, so the exact images
# that were checked can be pulled even if the tags move afterwards.
#
# Usage: changed_images.py (--base BASE | --registry [--pins FILE]) HEAD -f compose.yaml [-f ...]

import argparse
import functools
import hashlib
import json
import os
import re
import shlex
import subprocess
import sys
import tempfile
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor

# Matches a COPY or ADD instruction and captures everything after the keyword.
COPY_RE = re.compile(r'^\s*(?:COPY|ADD)\s+(.*)$', re.IGNORECASE)
# Splits leading --flag or --flag=value options from the rest of the arguments.
FLAGS_RE = re.compile(r'^((?:--\S+\s+)*)(.*)$')
# Captures the key="value" pairs of a WWW-Authenticate challenge.
CHALLENGE_RE = re.compile(r'(\w+)="([^"]*)"')
INDEX_TYPES = ', '.join([
    'application/vnd.oci.image.index.v1+json',
    'application/vnd.docker.distribution.manifest.list.v2+json',
])


def run(args, cwd=None):
    return subprocess.run(args, cwd=cwd, check=True, capture_output=True, text=True).stdout


def compose_services(compose_files, cwd):
    open(os.path.join(cwd, '.env.override'), 'a').close()
    cmd = shlex.split(os.environ.get('DOCKER_COMPOSE_CMD', 'docker compose'))
    cmd += ['--env-file', '.env', '--env-file', '.env.override']
    for f in compose_files:
        cmd += ['-f', f]
    cmd += ['config', '--no-path-resolution', '--format', 'json']
    services = json.loads(run(cmd, cwd=cwd))['services']
    built = {}
    for name, service in services.items():
        if service.get('build'):
            service['build'].pop('cache_from', None)
            built[name] = service
    return built


def source_prefix(context, src):
    glob = False
    for i, ch in enumerate(src):
        if ch in '*?[$':
            src = src[:i]
            glob = src != '' and not src.endswith('/')
            break
    prefix = os.path.normpath(os.path.join(context, src.lstrip('/')))
    return ('' if prefix == '.' else prefix), glob


def matches(path, prefix, glob):
    if glob or not prefix:
        return path.startswith(prefix)
    return path == prefix or path.startswith(prefix + '/')


def dockerfile_inputs(context, dockerfile):
    with open(dockerfile) as f:
        text = f.read().replace('\\\n', ' ')
    inputs = [
        (os.path.normpath(dockerfile), False),
        (os.path.normpath(os.path.join(context, '.dockerignore')), False),
    ]
    for line in text.splitlines():
        match = COPY_RE.match(line)
        if not match:
            continue
        flags, rest = FLAGS_RE.match(match.group(1).strip()).groups()
        if '--from' in flags:
            continue
        parts = json.loads(rest) if rest.startswith('[') else shlex.split(rest)
        inputs += [source_prefix(context, src) for src in parts[:-1] if '://' not in src]
    return inputs


def registry_get(url, token, accept=None):
    request = urllib.request.Request(url)
    if token:
        request.add_header('Authorization', f'Bearer {token}')
    if accept:
        request.add_header('Accept', accept)
    with urllib.request.urlopen(request, timeout=30) as response:
        return response.read()


@functools.cache
def registry_token(host, repo):
    try:
        urllib.request.urlopen(f'https://{host}/v2/{repo}/tags/list', timeout=30)
        return ''
    except urllib.error.HTTPError as e:
        if e.code != 401:
            raise
        challenge = dict(CHALLENGE_RE.findall(e.headers.get('WWW-Authenticate', '')))
    query = urllib.parse.urlencode({
        'service': challenge.get('service', host),
        'scope': f'repository:{repo}:pull',
    })
    with urllib.request.urlopen(f"{challenge['realm']}?{query}", timeout=30) as response:
        return json.load(response)['token']


def image_revision(image):
    name, _, tag = image.rpartition(':')
    host, _, repo = name.partition('/')
    token = registry_token(host, repo)
    url = f'https://{host}/v2/{repo}'
    raw_index = registry_get(f'{url}/manifests/{tag}', token, INDEX_TYPES)
    pin = f'{name}@sha256:{hashlib.sha256(raw_index).hexdigest()}'
    index = json.loads(raw_index)
    for manifest in index.get('manifests', []):
        annotations = manifest.get('annotations') or {}
        if annotations.get('vnd.docker.reference.type') != 'attestation-manifest':
            continue
        attestation = json.loads(registry_get(
            f"{url}/manifests/{manifest['digest']}", token, manifest['mediaType']))
        for layer in attestation['layers']:
            predicate_type = (layer.get('annotations') or {}).get('in-toto.io/predicate-type', '')
            if 'slsa.dev/provenance' not in predicate_type:
                continue
            predicate = json.loads(registry_get(f"{url}/blobs/{layer['digest']}", token))['predicate']
            if predicate_type.endswith('/v1'):
                metadata = predicate['runDetails']['metadata']['buildkit_metadata']
            else:
                metadata = predicate['metadata']['https://mobyproject.org/buildkit@v1#metadata']
            return metadata['vcs']['revision'], pin
    raise LookupError('no provenance attestation found')


def registry_revisions(services):
    def revision(name):
        try:
            return image_revision(services[name]['image'])
        except Exception as e:
            print(f'{name}: could not read registry image revision: {e}', file=sys.stderr)
            return None, None

    with ThreadPoolExecutor(max_workers=8) as pool:
        return dict(zip(services, pool.map(revision, services)))


def compare(base, head, compose_files):
    try:
        run(['git', 'cat-file', '-e', f'{base}^{{commit}}'])
    except subprocess.CalledProcessError:
        run(['git', 'fetch', '--quiet', 'origin', base])
    changed = run(['git', 'diff', '--name-only', '--no-renames', base, head]).split()
    with tempfile.TemporaryDirectory() as tmp:
        base_dir = os.path.join(tmp, 'base')
        run(['git', 'worktree', 'add', '--detach', base_dir, base])
        try:
            base_services = compose_services(compose_files, base_dir)
        except subprocess.CalledProcessError as e:
            print(f'Could not read compose config at {base}: {e.stderr}', file=sys.stderr)
            base_services = {}
        finally:
            run(['git', 'worktree', 'remove', '--force', base_dir])
    return changed, base_services


def main():
    parser = argparse.ArgumentParser()
    base = parser.add_mutually_exclusive_group(required=True)
    base.add_argument('--base', help='commit to compare HEAD against')
    base.add_argument(
        '--registry',
        action='store_true',
        help='compare each image against the commit its registry image was built from',
    )
    parser.add_argument('--pins', help='with --registry, file to write the pinned images to')
    parser.add_argument('head')
    parser.add_argument('-f', dest='compose_files', action='append', required=True)
    args = parser.parse_args()
    if args.pins and not args.registry:
        parser.error('--pins requires --registry')

    head_services = compose_services(args.compose_files, os.getcwd())
    pins = {}
    if args.registry:
        images = registry_revisions(head_services)
        revisions = {name: revision for name, (revision, _) in images.items()}
        pins = {name: pin for name, (_, pin) in images.items()}
    else:
        revisions = dict.fromkeys(head_services, args.base)

    affected = {name for name, revision in revisions.items() if revision is None}
    for revision in sorted(set(revisions.values()) - {None}):
        names = sorted(name for name in head_services if revisions[name] == revision)
        print(f'Comparing {args.head} against {revision} for: {" ".join(names)}', file=sys.stderr)
        try:
            changed, base_services = compare(revision, args.head, args.compose_files)
        except subprocess.CalledProcessError as e:
            print(f'Could not compare against {revision}: {e.stderr}', file=sys.stderr)
            affected.update(names)
            continue
        for name in names:
            build = head_services[name]['build']
            context = build.get('context', '.')
            inputs = dockerfile_inputs(context, os.path.join(context, build['dockerfile']))
            if (
                base_services.get(name, {}).get('build') != build
                or any(matches(path, *source) for path in changed for source in inputs)
            ):
                affected.add(name)

    if args.pins:
        with open(args.pins, 'w') as f:
            f.write(' '.join(
                f"{head_services[name]['image']}={pins[name]}"
                for name in sorted(set(head_services) - affected)
            ))
    print(' '.join(sorted(affected)))


if __name__ == '__main__':
    main()
