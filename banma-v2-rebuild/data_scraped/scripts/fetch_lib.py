"""Polite fetcher: >=1.5s between requests, caches to raw/, logs URL/time/status/headers."""
import time, json, hashlib, datetime, pathlib, urllib.request, urllib.error
BASE = pathlib.Path('/home/workdir/banma-v2-rebuild/data_scraped')
RAW = BASE / 'raw'
LOG = BASE / 'raw' / 'fetch_log.jsonl'
UA = 'Mozilla/5.0 (compatible; research; low-rate)'
_last = [0.0]
JST = datetime.timezone(datetime.timedelta(hours=9))

def now_jst():
    return datetime.datetime.now(JST).isoformat(timespec='seconds')

def fetch(url, dest, min_interval=1.5, force=False):
    dest = pathlib.Path(dest)
    if dest.exists() and not force and dest.stat().st_size > 0:
        return dest.read_bytes(), 'cached', None
    wait = min_interval - (time.monotonic() - _last[0])
    if wait > 0:
        time.sleep(wait)
    req = urllib.request.Request(url, headers={'User-Agent': UA})
    status, hdrs, body, err = None, {}, b'', None
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            status = r.status
            hdrs = {k: v for k, v in r.headers.items() if k.lower() in ('last-modified', 'date', 'content-type', 'content-length', 'etag')}
            body = r.read()
    except urllib.error.HTTPError as e:
        status, err = e.code, str(e)
    except Exception as e:
        err = repr(e)
    finally:
        _last[0] = time.monotonic()
    rec = dict(url=url, fetched_at_jst=now_jst(), status=status, bytes=len(body), headers=hdrs, error=err, dest=str(dest.relative_to(BASE)) if dest.is_absolute() else str(dest))
    with open(LOG, 'a') as f:
        f.write(json.dumps(rec, ensure_ascii=False) + '\n')
    if status == 200 and body:
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(body)
        return body, 'downloaded', rec
    return None, 'error', rec
