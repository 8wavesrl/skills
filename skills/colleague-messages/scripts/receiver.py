#!/usr/bin/env python3
"""Install, check or remove the colleague-messages receiver on macOS.

The receiver (sessionDropReceiver.mjs, next to this script) asks Eight Wave Agent Studio for the
messages colleagues sent you, shows each one in a macOS dialog and delivers the accepted ones to
the T3 Code thread you pick. This script runs it as a LaunchAgent: it starts at login and again
after a crash.

Usage:
  python3 receiver.py install --projects ~/www/repo-a,~/www/repo-b [--url URL] [--key-file PATH]
                              [--poll-seconds N] [--node PATH]
  python3 receiver.py status
  python3 receiver.py uninstall [--purge]

It writes only in your home folder (~/.config/session-drop, ~/Library/LaunchAgents,
~/Library/Logs) and never prints the API key.
"""
import argparse
import filecmp
import json
import os
import plistlib
import shutil
import stat
import subprocess
import sys
import time
from pathlib import Path

LABEL = 'it.8wave.colleague-messages'
HOME = Path.home()
CONFIG = HOME / '.config' / 'session-drop'
DEFAULT_KEY = CONFIG / 'key'
BUNDLED = Path(__file__).resolve().parent / 'sessionDropReceiver.mjs'
INSTALLED = CONFIG / 'sessionDropReceiver.mjs'
PLIST = HOME / 'Library' / 'LaunchAgents' / f'{LABEL}.plist'
LOG = HOME / 'Library' / 'Logs' / 'colleague-messages.log'
# Where the receiver keeps the outcomes Agent Studio has not recorded yet.
UNREPORTED = HOME / '.session-drop-receiver' / 'unreported.json'
T3 = HOME / '.t3' / 'bin' / 't3'
DEFAULT_URL = 'https://ai-api.8wave.it'
DOMAIN = f'gui/{os.getuid()}'
SERVICE = f'{DOMAIN}/{LABEL}'
START_WAIT_SECONDS = 10
# How long install watches the first check for an error (a wrong key, the feature off).
FIRST_POLL_SECONDS = 5
# Agent Studio's API keys allow 1000 requests and reset the count only after an hour with none,
# so a receiver that never pauses runs out after 1000 checks. Every 45 seconds that is about
# twelve hours, a working day; a Mac asleep for the night resets it. Above 60 seconds a colleague
# would see the receiver offline between two checks.
DEFAULT_POLL_SECONDS = 45
MAX_POLL_SECONDS = 55
LOG_LINES = 15
LOG_TAIL_BYTES = 64 * 1024


def fail(message):
    sys.stdout.flush()
    print(message, file=sys.stderr)
    sys.exit(1)


def launchctl(*args):
    return subprocess.run(['launchctl', *args], capture_output=True, text=True)


def service_info():
    """What launchd reports for the LaunchAgent (state, pid, last exit code), None if not loaded."""
    result = launchctl('print', SERVICE)
    if result.returncode != 0:
        return None
    info = {}
    for line in result.stdout.splitlines():
        key, sep, value = line.strip().partition(' = ')
        if sep and key in ('state', 'pid', 'last exit code'):
            info.setdefault(key, value)
    return info


def stop_service():
    """Unloads the LaunchAgent and waits until launchd has let it go: bootout returns earlier.

    Stops the script when launchd still holds the service after the wait, so nothing is
    overwritten or deleted under a receiver that is still running.
    """
    if service_info() is None:
        return
    result = launchctl('bootout', SERVICE)
    deadline = time.time() + START_WAIT_SECONDS
    while service_info() is not None and time.time() < deadline:
        time.sleep(0.25)
    if service_info() is not None:
        fail('launchd did not unload the receiver (' + (result.stderr or result.stdout).strip()
             + f'): try again, or run launchctl bootout {SERVICE}.')


def receiver_pids():
    """Every receiver process of this user, whoever started it (not an editor open on the file)."""
    result = subprocess.run(['pgrep', '-u', str(os.getuid()), '-f',
                             'node .*sessionDropReceiver[.]mjs'],
                            capture_output=True, text=True)
    return [int(pid) for pid in result.stdout.split()]


def own_pid(info):
    pid = (info or {}).get('pid', '')
    return int(pid) if pid.isdigit() else None


def installed_settings():
    if not PLIST.exists():
        return {}
    try:
        return plistlib.loads(PLIST.read_bytes()).get('EnvironmentVariables', {})
    except (OSError, plistlib.InvalidFileException, ValueError):
        print(f'{PLIST} is unreadable: install writes it again.')
        return {}


def node_binary(explicit):
    # Not resolved: Homebrew's /opt/homebrew/bin/node survives an upgrade, the Cellar path does not.
    node = explicit or shutil.which('node')
    if not node:
        fail('Node not found: install Node 18 or later, or pass --node /path/to/node.')
    node = os.path.abspath(os.path.expanduser(node))
    result = subprocess.run([node, '--version'], capture_output=True, text=True)
    version = result.stdout.strip()
    try:
        major = int(version.lstrip('v').split('.')[0])
    except ValueError:
        fail(f'Could not read the version of {node}.')
    if major < 18:
        fail(f'{node} is {version}: the receiver needs Node 18 or later.')
    return node


def project_folders(value):
    folders = []
    for entry in value.split(','):
        entry = entry.strip()
        if not entry:
            continue
        folder = Path(entry).expanduser().absolute()
        if not folder.is_dir():
            fail(f'{folder} is not a folder: --projects takes the folders of your T3 projects.')
        folders.append(str(folder))
    if not folders:
        fail('--projects needs at least one T3 project folder.')
    for folder in folders:
        # The receiver lists a project's threads and starts new ones there: a folder T3 does not
        # know would only fail later, in the dialog.
        try:
            listed = subprocess.run([str(T3), 'thread', 'list', '--project', folder, '--json'],
                                    capture_output=True, text=True, timeout=15)
        except subprocess.TimeoutExpired:
            print(f'Could not check {folder}: T3 Code did not answer in 15 seconds.')
            continue
        if listed.returncode != 0:
            answer = (listed.stderr or listed.stdout).strip()
            if 'No T3 Code project matches' in answer:
                fail(f'{folder} is not a T3 Code project: add it in T3 Code first, or pick another.')
            print(f'Could not check {folder} with T3 Code ({answer[:120]}): is T3 Code running?')
    return folders


def check_key(path):
    if not path.is_file():
        fail(f'No API key in {path}: create one in Agent Studio (Profile, Integrations, API key) '
             'and save it there with mode 600.')
    if not path.read_text().strip():
        fail(f'{path} is empty.')
    if stat.S_IMODE(path.stat().st_mode) & 0o077:
        fail(f'{path} is readable by others: run chmod 600 on it, then install again.')


def unreported_count():
    """Decisions the receiver took but could not report yet: it retries them at every check.

    None when the file is there but unreadable, so a caller does not mistake it for none.
    """
    if not UNREPORTED.exists():
        return 0
    try:
        return len(json.loads(UNREPORTED.read_text()))
    except (OSError, ValueError):
        return None


def log_size():
    return LOG.stat().st_size if LOG.exists() else 0


def log_tail():
    """The last lines of the log, read from its end: a crash loop can make it long."""
    with LOG.open('rb') as handle:
        handle.seek(max(0, LOG.stat().st_size - LOG_TAIL_BYTES))
        return handle.read().decode('utf-8', 'replace').splitlines()[-LOG_LINES:]


def mentions(lines, text):
    return any(text in line for line in lines)


def new_log_lines(offset):
    if not LOG.exists():
        return []
    with LOG.open('rb') as handle:
        handle.seek(offset)
        return handle.read().decode('utf-8', 'replace').splitlines()


def install(args):
    if sys.platform != 'darwin':
        fail('The receiver needs macOS: it asks with macOS dialogs.')
    if launchctl('print', DOMAIN).returncode != 0:
        fail('No graphical session for this user (over SSH?): install from a Terminal on the Mac.')
    if not 15 <= args.poll_seconds <= MAX_POLL_SECONDS:
        fail(f'--poll-seconds goes from 15 to {MAX_POLL_SECONDS}.')
    node = node_binary(args.node)
    if not T3.exists():
        fail(f'T3 Code CLI not found at {T3}: install T3 Code first.')
    key = Path(args.key_file).expanduser().absolute()
    check_key(key)
    folders = project_folders(args.projects)

    # Checked before stopping the LaunchAgent, so a refusal leaves everything as it was.
    others = [pid for pid in receiver_pids() if pid != own_pid(service_info())]
    if others:
        fail('Another receiver is running (pid ' + ', '.join(map(str, others)) + '): stop it '
             'first, or every message shows twice.')

    stop_service()
    CONFIG.mkdir(parents=True, exist_ok=True)
    CONFIG.chmod(0o700)
    shutil.copyfile(BUNDLED, INSTALLED)
    INSTALLED.chmod(0o600)
    LOG.parent.mkdir(parents=True, exist_ok=True)
    PLIST.parent.mkdir(parents=True, exist_ok=True)
    with PLIST.open('wb') as handle:
        plistlib.dump({
            'Label': LABEL,
            'ProgramArguments': [node, '--dns-result-order=ipv4first', str(INSTALLED)],
            'EnvironmentVariables': {
                'SESSION_DROP_URL': args.url.rstrip('/'),
                'SESSION_DROP_KEY_FILE': str(key),
                'SESSION_DROP_PROJECTS': ','.join(folders),
                'SESSION_DROP_POLL_SECONDS': str(args.poll_seconds),
                'PATH': f'{Path(node).parent}:/usr/bin:/bin:/usr/sbin:/sbin',
            },
            'RunAtLoad': True,
            # The receiver exits 0 only when asked to stop: anything else starts it again.
            'KeepAlive': {'SuccessfulExit': False},
            'ThrottleInterval': 30,
            'StandardOutPath': str(LOG),
            'StandardErrorPath': str(LOG),
        }, handle)

    offset = log_size()
    launchctl('enable', SERVICE)
    result = launchctl('bootstrap', DOMAIN, str(PLIST))
    if result.returncode != 0:
        fail('launchctl bootstrap failed: ' + (result.stderr or result.stdout).strip())

    deadline = time.time() + START_WAIT_SECONDS
    lines = []
    while time.time() < deadline and not mentions(lines, 'receiver on'):
        time.sleep(0.5)
        lines = new_log_lines(offset)
    # "receiver on" comes before the first check, and a check that works writes nothing: watch
    # the first one for an error before calling the installation good.
    deadline = time.time() + FIRST_POLL_SECONDS
    while (mentions(lines, 'receiver on') and time.time() < deadline
           and not mentions(lines, 'poll failed')):
        time.sleep(0.5)
        lines = new_log_lines(offset)
    for line in lines:
        print(line)
    info = service_info() or {}
    if not mentions(lines, 'receiver on') or info.get('state') != 'running':
        fail(f'The receiver did not start: see {LOG} and run status.')
    if mentions(lines, 'poll failed'):
        fail('The receiver runs but its first check failed (the line above): fix the cause, then '
             'install again.')
    print(f'Receiver running (pid {info.get("pid")}), asking {args.url} every '
          f'{args.poll_seconds} seconds. Log: {LOG}')


def status(_args):
    info = service_info()
    if info is None:
        print('LaunchAgent: not loaded' + ('' if PLIST.exists() else ', not installed'))
    else:
        details = [info.get('state', 'unknown state')]
        if 'pid' in info:
            details.append(f'pid {info["pid"]}')
        if 'last exit code' in info:
            details.append(f'last exit code {info["last exit code"]}')
        print('LaunchAgent: ' + ', '.join(details))

    settings = installed_settings()
    if settings:
        print(f'Agent Studio: {settings.get("SESSION_DROP_URL")}')
        print(f'Projects: {settings.get("SESSION_DROP_PROJECTS")}')
    key = Path(settings.get('SESSION_DROP_KEY_FILE', DEFAULT_KEY))
    if key.is_file():
        mode = stat.S_IMODE(key.stat().st_mode)
        notes = '' if key.read_text().strip() else ', EMPTY'
        if mode & 0o077:
            notes += ', readable by others: chmod 600 it'
        print(f'Key file: {key}, mode {mode:o}{notes}')
    else:
        print(f'Key file: missing ({key})')

    if INSTALLED.exists():
        same = filecmp.cmp(BUNDLED, INSTALLED, shallow=False)
        print('Receiver copy: ' + ('same as this skill' if same
                                   else 'differs from this skill, run install again'))

    others = [pid for pid in receiver_pids() if pid != own_pid(info)]
    if others:
        print('Other receivers running: pid ' + ', '.join(map(str, others))
              + ' (every message would show twice)')

    pending = unreported_count()
    if pending is None:
        print(f'Outcomes not reported to Agent Studio yet: {UNREPORTED} is unreadable')
    elif pending:
        print(f'Outcomes not reported to Agent Studio yet: {pending} (retried at every check)')

    if LOG.exists():
        print(f'Last lines of {LOG} (UTC):')
        for line in log_tail():
            print(f'  {line}')


def uninstall(args):
    settings = installed_settings()
    stop_service()
    if PLIST.exists():
        PLIST.unlink()
    print('LaunchAgent stopped and removed.')
    if not args.purge:
        print('Kept: the receiver copy, the key file and the log (add --purge to delete them).')
        return

    INSTALLED.unlink(missing_ok=True)
    key = Path(settings.get('SESSION_DROP_KEY_FILE', DEFAULT_KEY))
    if key.parent == CONFIG:
        if key.exists():
            key.unlink()
            print(f'Deleted the key file {key}.')
    else:
        print(f'Kept the key file {key}: it is outside {CONFIG}.')
    if UNREPORTED.exists():
        if receiver_pids():
            # Every receiver keeps its outcomes in the same file: a manual one still needs it.
            print(f'Kept {UNREPORTED}: another receiver is still running and uses it.')
        else:
            pending = unreported_count()
            if pending is None or pending:
                count = 'an unknown number of' if pending is None else str(pending)
                print(f'Dropped {count} outcome(s) Agent Studio had not recorded: those messages '
                      'stay undecided there until they expire.')
            UNREPORTED.unlink()
            if not any(UNREPORTED.parent.iterdir()):
                UNREPORTED.parent.rmdir()
    LOG.unlink(missing_ok=True)
    if CONFIG.exists() and not any(CONFIG.iterdir()):
        CONFIG.rmdir()
    print('Deleted the receiver copy and the log.')
    print('The key still works until you revoke it in Agent Studio (Profile, Integrations, API key).')


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    commands = parser.add_subparsers(dest='command', required=True)
    install_parser = commands.add_parser('install', help='install and start the LaunchAgent')
    install_parser.add_argument('--projects', required=True,
                                help='comma-separated folders of the T3 projects to receive into')
    install_parser.add_argument('--url', default=DEFAULT_URL,
                                help=f'Agent Studio API address (default {DEFAULT_URL})')
    install_parser.add_argument('--key-file', default=str(DEFAULT_KEY),
                                help=f'file holding your API key (default {DEFAULT_KEY})')
    install_parser.add_argument('--poll-seconds', type=int, default=DEFAULT_POLL_SECONDS,
                                help=f'seconds between two checks, 15 to {MAX_POLL_SECONDS} '
                                     f'(default {DEFAULT_POLL_SECONDS}: see the comment on it)')
    install_parser.add_argument('--node', help='Node binary (default: the node on PATH)')
    commands.add_parser('status', help='show the receiver state and its last log lines')
    uninstall_parser = commands.add_parser('uninstall', help='stop and remove the LaunchAgent')
    uninstall_parser.add_argument('--purge', action='store_true',
                                  help='also delete the receiver copy, the key file and the log')
    args = parser.parse_args()
    {'install': install, 'status': status, 'uninstall': uninstall}[args.command](args)


if __name__ == '__main__':
    main()
