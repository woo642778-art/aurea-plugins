"""The downloader of the AUREA tools page: yt-dlp behind three questions (check, download, update).

The way yt-dlp is driven (options, WebView-style JavaScript provider, error handling)
follows assets/downloader/am_dl.py of AbsentMotion (Apache-2.0); choosing formats,
joining picture and sound, cookies and updates are new.
"""
import copy
import ctypes
import hashlib
import json
import os
import re
import time

import yt_dlp
from yt_dlp.extractor.youtube.jsc._builtin.ejs import EJSBaseJCP
from yt_dlp.extractor.youtube.jsc.provider import JsChallengeProviderError, register_preference, register_provider
from yt_dlp.utils import DownloadCancelled, sanitize_filename

import containers

_KEEP = 20 * 60
_last, _warned, _host = {}, [], {}
_ENGINE = 'https://github.com/yt-dlp/yt-dlp/releases/latest/download/'


def bind(**addresses):
    c, s, v = ctypes.CFUNCTYPE, ctypes.c_char_p, ctypes.c_void_p
    kinds = {'next': c(v), 'result': c(None, s), 'progress': c(ctypes.c_int, ctypes.c_double, s), 'js': c(v, s), 'log': c(None, s), 'free': c(None, v)}
    for name, address in addresses.items():
        _host[name] = kinds[name](address)


def _text(pointer):
    if not pointer:
        return ''
    try:
        return ctypes.string_at(pointer).decode('utf-8', 'replace')
    finally:
        _host['free'](pointer)


def _progress(part, phase):
    if _host['progress'](max(0.0, min(1.0, part)), phase.encode()):
        raise DownloadCancelled('cancelled')


@register_provider
class AureaJCP(EJSBaseJCP):
    PROVIDER_NAME = 'jscore'
    JS_RUNTIME_NAME = 'jscore'

    def is_available(self):
        return self._available

    def _run_js_runtime(self, stdin, /):
        answer = _text(_host['js'](stdin.encode('utf-8')))
        if answer[:1] != '+':
            raise JsChallengeProviderError(answer[1:] or 'the JavaScript engine gave no answer')
        return answer[1:]


@register_preference(AureaJCP)
def _prefer(provider, requests):
    return 1000


class _Logger:
    def debug(self, text):
        pass

    info = debug

    def warning(self, text):
        _warned.append(text)
        _host['log'](('warning: ' + text).encode('utf-8', 'replace'))

    def error(self, text):
        _host['log'](('error: ' + text).encode('utf-8', 'replace'))


def _options(request, **extra):
    options = {
        'quiet': True, 'no_warnings': False, 'noprogress': True, 'logger': _Logger(),
        'color': {'stdout': 'no_color', 'stderr': 'no_color'},
        'noplaylist': True, 'playlist_items': '1:30', 'ignore_no_formats_error': True, 'js_runtimes': {},
        'cachedir': request['cache'], 'socket_timeout': 20, 'retries': 3, 'fragment_retries': 5, 'extractor_retries': 2,
        'concurrent_fragment_downloads': 4, 'overwrites': True, 'fixup': 'never', 'hls_prefer_native': True,
        'format': lambda context: [],
    }
    if request.get('cookies') and os.path.isfile(request['cookies']):
        options['cookiefile'] = request['cookies']
    options.update(extra)
    return options


def _entries(info):
    if info.get('_type') != 'playlist':
        return [info]
    found = [entry for entry in (info.get('entries') or []) if entry]
    for entry in found:
        for key in ('extractor', 'extractor_key', 'webpage_url', 'original_url', 'webpage_url_basename', 'webpage_url_domain'):
            if entry.get(key) is None and info.get(key) is not None:
                entry[key] = info[key]
    return found


def _formats(entry):
    found = entry.get('formats')
    if found is None:
        found = [entry] if entry.get('url') else []
    return [f for f in found if not (f.get('vcodec') == 'none' and f.get('acodec') == 'none') and f.get('ext') != 'mhtml' and not f.get('has_drm')]


def _codec(f):
    v = (f.get('vcodec') or '').lower()
    if v.startswith(('avc', 'h264')):
        return 0, 'H.264'
    if v.startswith(('hvc', 'hev', 'h265', 'hevc', 'bytevc1')):
        return 1, 'HEVC'
    if v.startswith('av01') or v == 'av1':
        return 3, 'AV1'
    if v.startswith(('vp8', 'vp9', 'vp09')):
        return 4, 'VP9'
    return 2, (f.get('ext') or '').upper()


def _road(f):
    p = f.get('protocol') or ''
    return 0 if p in ('https', 'http') else 1 if p == 'http_dash_segments' else 2 if p.startswith('m3u8') else 3


def _bytes(f, entry):
    size = f.get('filesize') or f.get('filesize_approx')
    if not size and f.get('tbr') and entry.get('duration'):
        size = f['tbr'] * entry['duration'] * 125
    return int(size or 0)


def _mp4(f):
    return f.get('ext') in ('mp4', 'm4a', 'm4v', 'mov', '3gp')


def _choices(entry):
    """What to offer: the best H.264 or HEVC file of every height, AV1 above them, and the sound alone."""
    formats = [f for f in _formats(entry) if _road(f) < 3]
    pictures = [f for f in formats if f.get('vcodec') != 'none']
    sounds = [f for f in formats if f.get('vcodec') == 'none' and _mp4(f)]
    sound = max(sounds, default=None, key=lambda f: (
        -1 if f.get('language_preference') is None else f['language_preference'], (f.get('acodec') or '').startswith('mp4a'), -_road(f), f.get('abr') or f.get('tbr') or 0))
    best = {}
    for f in pictures:
        joined = f.get('acodec') != 'none'
        if not joined and not (_mp4(f) and sound) and any(g.get('acodec') != 'none' or _mp4(g) for g in pictures):
            continue  # a silent file that cannot get its sound here
        rank = (_codec(f)[0], _road(f), -(f.get('fps') or 0), not joined, -(f.get('tbr') or 0))
        # the short side: a vertical 1080x1920 clip is "1080p"
        side = min(f.get('width') or f.get('height') or 0, f.get('height') or f.get('width') or 0)
        if side not in best or rank < best[side][0]:
            best[side] = (rank, f)
    easy = max((s for s, (r, _) in best.items() if r[0] < 3), default=0)
    rows = []
    for side in sorted(best, reverse=True):
        rank, f = best[side]
        if rank[0] >= 3 and side <= easy:
            continue
        extra = sound if f.get('acodec') == 'none' and _mp4(f) else None
        fps = f.get('fps') or 0
        rows.append({
            'id': f"{f.get('format_id')}" + (f"+{extra['format_id']}" if extra else ''), 'kind': 'video',
            'label': (f'{side}p' if side else 'MP4') + (f' {round(fps)}fps' if fps > 31 else ''), 'codec': _codec(f)[1],
            'silent': f.get('acodec') == 'none' and not extra, 'size': _bytes(f, entry) + (_bytes(extra, entry) if extra else 0),
        })
    if sound:
        rows.append({'id': sound['format_id'], 'kind': 'audio', 'label': 'M4A', 'codec': 'AAC', 'size': _bytes(sound, entry)})
    if not rows and entry.get('thumbnails') and not _formats(entry):
        rows.append({'id': 'picture', 'kind': 'image', 'label': 'JPG', 'codec': '', 'size': 0})
    return rows


def _preview(entry):
    pictures = [t for t in (entry.get('thumbnails') or []) if t.get('url')]
    sized = sorted((t for t in pictures if 200 <= (t.get('width') or 0) <= 1300), key=lambda t: t['width'])
    return entry.get('thumbnail') or (sized or pictures[-1:] or [{'url': None}])[0]['url']


def _title(entry):
    title = entry.get('title') or ''
    caption = (entry.get('description') or '').strip().split('\n')[0][:120]
    return caption if caption and (not title or title.startswith(('Video by ', 'Post by ', 'Photo by '))) else title


def _check(request):
    _warned.clear()
    with yt_dlp.YoutubeDL(_options(request)) as ydl:
        info = ydl.sanitize_info(ydl.extract_info(request['url'], download=False))
    entries = _entries(info)
    items = [{'index': i, 'title': _title(e), 'duration': e.get('duration'), 'thumb': _preview(e), 'live': e.get('live_status') == 'is_live', 'options': _choices(e)}
             for i, e in enumerate(entries)]
    if not any(item['options'] for item in items):
        raise RuntimeError(next((t for t in _warned if 'not a bot' in t or '429' in t or 'DRM' in t or 'login' in t.lower()), None) or 'no formats: ' + '; '.join(_warned[-2:]))
    _last.clear()
    _last.update(url=request['url'], entries=entries, at=time.monotonic())
    return {'title': _title(info) or items[0]['title'], 'site': info.get('extractor_key'), 'items': [i for i in items if i['options']]}


def _entry(request):
    if _last.get('url') != request['url'] or time.monotonic() - _last.get('at', 0) > _KEEP:
        _check(request)
    return copy.deepcopy(_last['entries'][request['item']])


def _fetch(request, wanted, out, start, span):
    last = [0.0]

    def hook(status):
        now = time.monotonic()
        if status.get('status') != 'finished' and now - last[0] < 0.15:
            return
        last[0] = now
        total = status.get('total_bytes') or status.get('total_bytes_estimate') or 0
        if status.get('fragment_count'):
            part = (status.get('fragment_index') or 0) / status['fragment_count']
        else:
            part = (status.get('downloaded_bytes') or 0) / total if total else 0
        _progress(start + span * min(1.0, part), 'download')

    def choose(context):
        exact = [f for f in context['formats'] if f.get('format_id') == wanted]
        return exact[:1] or (context['formats'][:1] if len(context['formats']) == 1 else [])

    options = _options(request, format=choose, outtmpl={'default': out.replace('%', '%%') + '.%(ext)s'}, progress_hooks=[hook])
    with yt_dlp.YoutubeDL(options) as ydl:
        done = ydl.process_ie_result(_entry(request), download=True)
    path = next((f.get('filepath') for f in done.get('requested_downloads') or [] if f.get('filepath')), None)
    if not path or not os.path.exists(path):
        raise RuntimeError('the download left no file')
    return path


def _picture(request, entry, out):
    urls = [t['url'] for t in reversed(entry.get('thumbnails') or []) if t.get('url')]
    with yt_dlp.YoutubeDL(_options(request)) as ydl:
        for url in urls[:3]:
            try:
                data = ydl.urlopen(url).read()
            except Exception as error:
                _host['log'](f'picture: {error}'.encode())
                continue
            ext = 'png' if data[:4] == b'\x89PNG' else 'webp' if data[8:12] == b'WEBP' else 'jpg'
            with open(f'{out}.{ext}', 'wb') as f:
                f.write(data)
            return f'{out}.{ext}'
    raise RuntimeError('no picture could be downloaded')


def _fragmented(path):
    with open(path, 'rb') as f:
        try:
            return any(k == b'moof' for k, _, _ in containers._boxes(f, 0, os.path.getsize(path)))
        except Exception:
            return False


def _free(folder, name, ext):
    path, n = os.path.join(folder, name + ext), 2
    while os.path.exists(path):
        path, n = os.path.join(folder, f'{name} {n}{ext}'), n + 1
    return path


def _download(request):
    entry, option = _entry(request), request['option']
    os.makedirs(request['out'], exist_ok=True)
    work = os.path.join(request['cache'], 'work')
    os.makedirs(work, exist_ok=True)
    for old in os.listdir(work):
        os.remove(os.path.join(work, old))
    name = re.sub(r'\s+', ' ', sanitize_filename(_title(entry) or 'video')).strip(' .')[:60].strip() or 'video'
    base = os.path.join(work, 'part')
    try:
        if option == 'picture':
            made = _picture(request, entry, base)
            target = _free(request['out'], name, os.path.splitext(made)[1])
            os.replace(made, target)
            return {'path': target}
        first, _, second = option.partition('+')
        only_sound = request.get('kind') == 'audio'
        a = _fetch(request, first, base + '1', 0.0, 0.82 if second else 0.95)
        b = _fetch(request, second, base + '2', 0.82, 0.13) if second else None
        _progress(0.96, 'join')
        parts = []
        for path in filter(None, (a, b)):
            if containers.is_ts(path):
                path = containers.remux(path, path + '.mp4')
            parts.append(path)
        ext = '.m4a' if only_sound else '.mp4' if _mp4({'ext': os.path.splitext(parts[0])[1][1:]}) else os.path.splitext(parts[0])[1]
        target = _free(request['out'], name, ext)
        if len(parts) == 2:
            containers.join(parts[0], parts[1], target + '.part')
        elif ext in ('.mp4', '.m4a') and _fragmented(parts[0]):
            containers.join(None if only_sound else parts[0], parts[0] if only_sound else None, target + '.part')
        else:
            os.replace(parts[0], target + '.part')
        os.replace(target + '.part', target)
        return {'path': target, 'size': os.path.getsize(target)}
    finally:
        for old in os.listdir(work):
            os.remove(os.path.join(work, old))


def _version():
    from yt_dlp.version import __version__
    return __version__


def _update(request):
    """The current yt-dlp from its GitHub releases, checked against its list of hashes. Used from the next start on."""
    with yt_dlp.YoutubeDL(_options(request)) as ydl:
        sums = ydl.urlopen(_ENGINE + 'SHA2-256SUMS').read().decode()
        want = next(line.split()[0] for line in sums.splitlines() if line.split()[1:] == ['yt-dlp'])
        response = ydl.urlopen(_ENGINE + 'yt-dlp')
        total, data = int(response.headers.get('Content-Length') or 0), b''
        while chunk := response.read(1 << 16):
            data += chunk
            _progress(len(data) / total if total else 0, 'update')
    if hashlib.sha256(data).hexdigest() != want:
        raise RuntimeError('the update arrived damaged')
    with open(request['engine'] + '.part', 'wb') as f:
        f.write(data)
    os.replace(request['engine'] + '.part', request['engine'])
    return {'restart': True}


_OPS = {'check': _check, 'download': _download, 'update': _update, 'version': lambda request: {'version': _version()}}


def serve():
    while True:
        request = json.loads(_text(_host['next']()))
        try:
            answer = {'ok': True, 'data': _OPS[request['op']](request)}
        except DownloadCancelled:
            answer = {'ok': False, 'cancelled': True, 'error': 'cancelled'}
        except BaseException as error:
            answer = {'ok': False, 'error': re.sub(r'\x1b\[[0-9;]*m', '', str(error)) or type(error).__name__}
        answer.update(op=request['op'], tag=request.get('tag'))
        _host['result'](json.dumps(answer).encode())
