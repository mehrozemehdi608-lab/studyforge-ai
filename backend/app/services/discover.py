"""Optional metadata discovery; never generates citations or uses an AI provider."""
import hashlib
import html
from html.parser import HTMLParser
import json
import os
import re
import threading
import time
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
import math
from urllib.parse import quote, urlencode

import httpx
from sqlalchemy import delete
from sqlalchemy.exc import IntegrityError
from ..models import ResourceCache

_crossref_lock = threading.Lock()
_crossref_next = 0.0
_youtube_lock = threading.Lock()


class LookupFailure(Exception):
    pass


class PlainText(HTMLParser):
    def __init__(self):
        super().__init__()
        self.parts = []
        self.skip = 0

    def handle_starttag(self, tag, attrs):
        if tag in ('script', 'style'):
            self.skip += 1
        if tag in ('p', 'jats:p', 'br', 'div'):
            self.parts.append(' ')

    def handle_endtag(self, tag):
        if tag in ('script', 'style') and self.skip:
            self.skip -= 1
        self.parts.append(' ')

    def handle_data(self, data):
        if not self.skip:
            self.parts.append(data)


def text(value, limit=2000):
    if not isinstance(value, str):
        return ''
    parser = PlainText()
    parser.feed(value[:20000])
    result = ' '.join(''.join(parser.parts).split())
    return result[:limit]


def enabled(name):
    return os.getenv(name, 'true').strip().lower() == 'true'


def links(topic):
    return {'youtube': 'https://www.youtube.com/results?' + urlencode({'search_query': topic + ' lecture tutorial'}),
            'research': 'https://search.crossref.org/?' + urlencode({'q': topic})}


def purge_expired(db):
    db.execute(delete(ResourceCache).where(ResourceCache.expires_at <= time.time()))
    db.commit()


class DiscoverService:
    def __init__(self, transport=None):
        self.transport = transport

    def _get(self, url, params, headers=None):
        try:
            with httpx.Client(timeout=10, transport=self.transport, follow_redirects=False, trust_env=False) as client:
                with client.stream('GET', url, params=params, headers=headers) as response:
                    if response.status_code in (401, 403):
                        raise LookupFailure('Access denied. Check the server API key, API restrictions, and quota. No recommendations were invented.')
                    if response.status_code == 429:
                        retry = response.headers.get('Retry-After', '')
                        seconds = 60
                        if retry.isdigit() and len(retry) <= 10:
                            seconds = max(1, int(retry))
                        else:
                            try:
                                seconds = max(1, math.ceil(parsedate_to_datetime(retry).timestamp() - time.time()))
                            except (ValueError, TypeError, OverflowError):
                                pass
                        raise LookupFailure(f'Rate limit reached. Try again after {seconds} seconds.')
                    if response.status_code != 200:
                        raise LookupFailure('The resource service is unavailable. Use the search link or try later.')
                    data = bytearray()
                    for chunk in response.iter_bytes():
                        data.extend(chunk)
                        if len(data) > 2_000_000:
                            raise LookupFailure('The resource service returned an oversized response.')
            value = json.loads(data)
            if not isinstance(value, dict):
                raise ValueError()
            return value, dict(response.headers)
        except httpx.TimeoutException:
            raise LookupFailure('The resource search timed out. Use the search link or try again.')
        except httpx.HTTPError:
            raise LookupFailure('Unable to reach the resource service. Check your connection or use the search link.')
        except (ValueError, TypeError):
            raise LookupFailure('The resource service returned malformed metadata. No unverified citations are displayed.')

    def youtube(self, topic):
        key = os.getenv('YOUTUBE_API_KEY', '').strip()
        search, _ = self._get('https://www.googleapis.com/youtube/v3/search', {
            'key': key, 'part': 'snippet', 'q': topic + ' lecture tutorial', 'type': 'video',
            'order': 'relevance', 'safeSearch': 'strict', 'maxResults': 10,
        })
        if not isinstance(search.get('items'), list):
            raise LookupFailure('YouTube returned malformed search metadata.')
        ids = []
        for item in search['items']:
            video_id = item.get('id', {}).get('videoId') if isinstance(item, dict) and isinstance(item.get('id'), dict) else None
            if isinstance(video_id, str) and re.fullmatch(r'[A-Za-z0-9_-]{11}', video_id) and video_id not in ids:
                ids.append(video_id)
        if not ids:
            return []
        details, _ = self._get('https://www.googleapis.com/youtube/v3/videos', {
            'key': key, 'part': 'snippet,statistics', 'id': ','.join(ids),
        })
        if not isinstance(details.get('items'), list):
            raise LookupFailure('YouTube returned malformed video metadata.')
        candidates = []
        words = set(re.findall(r'\w+', topic.casefold())) - {'a', 'an', 'the', 'of', 'and'}
        seen = set()
        for item in details['items']:
            if not isinstance(item, dict) or item.get('id') not in ids or item['id'] in seen:
                continue
            snippet = item.get('snippet')
            stats = item.get('statistics', {})
            if not isinstance(snippet, dict) or not isinstance(stats, dict):
                continue
            title, channel = snippet.get('title'), snippet.get('channelTitle')
            if not isinstance(title, str) or not title.strip() or not isinstance(channel, str) or not channel.strip():
                continue
            title = html.unescape(title)
            haystack = set(re.findall(r'\w+', (title + ' ' + str(snippet.get('description', ''))).casefold()))
            if words and not words.issubset(haystack):
                continue
            title_match = words.issubset(set(re.findall(r'\w+', title.casefold())))
            views = stats.get('viewCount')
            view_count = int(views) if isinstance(views, str) and views.isdigit() and len(views) <= 20 else None
            thumbnails = snippet.get('thumbnails', {})
            thumbnail = None
            if isinstance(thumbnails, dict):
                for size in ('medium', 'high', 'default'):
                    value = thumbnails.get(size)
                    url = value.get('url') if isinstance(value, dict) else None
                    if isinstance(url, str) and re.fullmatch(r'https://(?:i\.ytimg\.com|img\.youtube\.com)/[^\s]+', url):
                        thumbnail = url
                        break
            seen.add(item['id'])
            candidates.append((title_match, view_count or 0, ids.index(item['id']), dict(
                id=item['id'], title=title[:500], channel=html.unescape(channel)[:200],
                thumbnail=thumbnail, view_count=view_count, url='https://www.youtube.com/watch?v=' + item['id'])))
        # StudyForge ordering, not a YouTube quality score: full title topic match
        # first, then actual views, then the API relevance order for ties.
        candidates.sort(key=lambda row: (-int(row[0]), -row[1], row[2]))
        return [row[3] for row in candidates[:3]]

    def research(self, topic):
        global _crossref_next
        params = {'query.bibliographic': topic, 'rows': 12, 'sort': 'relevance', 'order': 'desc'}
        mailto = os.getenv('CROSSREF_MAILTO', '').strip()
        if mailto:
            if not re.fullmatch(r'[^\s@]+@[^\s@]+\.[^\s@]+', mailto):
                raise LookupFailure('CROSSREF_MAILTO is invalid. Correct it or leave it blank for public access.')
            params['mailto'] = mailto
        # Conservative public-pool limit: one in-flight request and at most one
        # start/second. Headers can require a longer delay; never retry in a loop.
        with _crossref_lock:
            delay = _crossref_next - time.monotonic()
            if delay > 0:
                raise LookupFailure(f'Research lookup is cooling down. Try again in {max(1, int(delay)+1)} seconds.')
            _crossref_next = time.monotonic() + 1.1
            try:
                value, headers = self._get('https://api.crossref.org/works', params,
                    {'User-Agent': 'StudyForgeDiscover/1.0' + (f' (mailto:{mailto})' if mailto else '')})
                limit = headers.get('x-rate-limit-limit', '')
                interval = headers.get('x-rate-limit-interval', '')
                if limit.isdigit() and int(limit) > 0 and re.fullmatch(r'\d+(?:\.\d+)?s', interval):
                    _crossref_next = time.monotonic() + max(1.1, min(3600, float(interval[:-1])/int(limit)))
            except LookupFailure as error:
                if 'Rate limit' in str(error):
                    seconds = re.search(r'after (\d+) seconds', str(error))
                    _crossref_next = time.monotonic() + (int(seconds[1]) if seconds else 60)
                raise
        message = value.get('message')
        if value.get('status') != 'ok' or not isinstance(message, dict) or not isinstance(message.get('items'), list):
            raise LookupFailure('Crossref returned malformed scholarly metadata.')
        results, seen = [], set()
        terms = set(re.findall(r'\w+', topic.casefold())) - {'a', 'an', 'the', 'of', 'and'}
        types = {'journal-article': 'Journal article', 'proceedings-article': 'Conference paper', 'posted-content': 'Preprint / posted content', 'book-chapter': 'Scholarly book chapter'}
        for item in message['items']:
            if not isinstance(item, dict) or not isinstance(item.get('type'), str) or item['type'] not in types:
                continue
            titles = item.get('title')
            title = text(titles[0], 1000) if isinstance(titles, list) and titles else ''
            doi = item.get('DOI')
            if not title or not isinstance(doi, str) or not re.fullmatch(r'10\.\d{4,9}/[^\s<>]+', doi) or doi.casefold() in seen:
                continue
            authors = []
            if isinstance(item.get('author'), list):
                for author in item['author']:
                    if isinstance(author, dict):
                        name = text(author.get('name')) or ' '.join(filter(None, [text(author.get('given')), text(author.get('family'))]))
                        if name:
                            authors.append(name)
            year = None
            for field in ('published', 'published-print', 'published-online', 'issued'):
                date = item.get(field)
                parts = date.get('date-parts') if isinstance(date, dict) else None
                candidate = parts[0][0] if isinstance(parts, list) and parts and isinstance(parts[0], list) and parts[0] else None
                if type(candidate) is int and 1000 <= candidate <= datetime.now(timezone.utc).year + 1:
                    year = candidate
                    break
            abstract = text(item.get('abstract'), 5000) or None
            haystack = set(re.findall(r'\w+', (title + ' ' + (abstract or '')).casefold()))
            if not authors or year is None or (terms and not terms.issubset(haystack)):
                continue
            seen.add(doi.casefold())
            results.append(dict(title=title, authors=authors, year=year, doi=doi,
                                url='https://doi.org/' + quote(doi, safe='/'), abstract=abstract,
                                resource_type=types[item['type']], source='Crossref'))
            if len(results) == 3:
                break
        return results

    def section(self, service, topic, db):
        fallback = links(topic)[service]
        base = dict(items=[], status='unavailable', notice='', search_url=fallback, fetched_at=None)
        if service == 'youtube' and (not enabled('DISCOVER_YOUTUBE_ENABLED') or not os.getenv('YOUTUBE_API_KEY', '').strip()):
            return {**base, 'status': 'setup', 'notice': 'YouTube recommendations need an optional server-side YOUTUBE_API_KEY and DISCOVER_YOUTUBE_ENABLED=true. Use topic search without a key.'}
        if service == 'research' and not enabled('DISCOVER_RESEARCH_ENABLED'):
            return {**base, 'status': 'disabled', 'notice': 'Live Crossref lookup is disabled. Use the scholarly search link; no citations have been generated.'}
        key = hashlib.sha256(f'v1:{service}:{topic.casefold()}'.encode()).hexdigest()
        cached = db.get(ResourceCache, key)
        if cached and cached.expires_at > time.time():
            return {**cached.payload, 'status': 'cached'}
        try:
            if service == 'youtube':
                with _youtube_lock:
                    items = self.youtube(topic)
            else:
                items = self.research(topic)
            now = time.time()
            payload = {**base, 'status': 'live', 'items': items,
                       'notice': 'Retrieved metadata, not an endorsement of accuracy.' if items else 'No sufficiently relevant, complete metadata returned. Try the external topic search.',
                       'fetched_at': datetime.fromtimestamp(now, timezone.utc).isoformat()}
            row = cached or ResourceCache(key=key, service=service)
            row.payload, row.fetched_at, row.expires_at = payload, now, now + 86400
            db.add(row)
            try:
                db.commit()
            except IntegrityError:
                db.rollback()  # Another request populated the same cache key.
            return payload
        except LookupFailure as error:
            return {**base, 'notice': str(error)}
