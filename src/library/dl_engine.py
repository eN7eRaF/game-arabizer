# @arabizer-part indent=0
# ================= محرك التنزيل (على طريقة IDM) =================
# الملف يُنزَّل على عدة اتصالات في وقت واحد، كل اتصال يكتب جزءه في مكانه داخل ملف ‎.part‎ محجوز بحجمه الكامل.
# حين ينتهي اتصال يقسم أكبر جزء باقٍ نصفين ويأخذ نصفه (فلا يبقى اتصال واحد بطيء في آخر الملف).
# التقدم يُحفظ في ‎.part.json‎ بجانبه: إغلاق البرنامج أو انقطاع النت أو إغلاق الـ VPN لا يضيّع ما نُزّل.
# انقطاع النت: انتظار وإعادة محاولة بمهلات متزايدة. رفض الخادم للاتصالات الإضافية (429 / 503): يقل عددها وحده.
# تغيّر الملف على الخادم (الحجم أو ETag أو تاريخ التعديل): يبدأ من جديد بدل أن يدمج نسختين في ملف تالف.
DL_MAX_CONN = 4
DL_CHUNK = 256 * 1024
DL_MIN_SPLIT = 1 << 20  # لا يُقسم جزء باقيه أقل من ميغابايتين (يجب أن يبقى أكبر من DL_CHUNK)
DL_STALL = 30  # ثوانٍ بلا بيانات = الاتصال معلّق
DL_GIVE_UP = 15 * 60  # بلا أي تقدم ربع ساعة: يتوقف التنزيل (ويبقى قابلاً للاستئناف)
DL_BACKOFF = (5, 15, 30, 60)
DL_SAVE_EVERY = 2.0


class DlLinkExpired(StoreError):
    """الخادم رفض الرابط (انتهت صلاحيته أو صار مرتبطاً بعنوان آخر): يُطلب رابط جديد ويكمل نفس الأجزاء."""


class DlHtmlInstead(StoreError):
    """وصلت صفحة ويب بدل الملف (تحقق أو انتظار في موقع الاستضافة): التنزيل يحتاج المتصفح."""


class _DlRetry(Exception):
    """خطأ عابر (نت، مهلة، 5xx): يُعاد الاتصال بعد انتظار."""

    def __init__(self, why, busy=False):
        super().__init__(why)
        self.busy = busy  # 429 / 503: الخادم لا يريد اتصالات أكثر


def dl_url_clean(url):
    """الرابط كما يقبله الطلب: المسافات والعربي مرمّزة، وما رُمّز من قبل يبقى كما هو."""
    return urllib.parse.quote(url, safe="%/:=&?~#+!$,;'@()*[]")


def _dl_open(url, headers=None, start=None, end=None, timeout=DL_STALL):
    """طلب HTTP، مع Range إن طُلب جزء (end غير شامل). الأخطاء تُصنَّف: عابر / رابط منتهٍ / غير ذلك."""
    import socket
    import http.client
    hd = {"User-Agent": "GameArabizer/" + VERSION}
    hd.update(headers or {})
    if start is not None:
        hd["Range"] = "bytes=%d-%s" % (start, "" if end is None else end - 1)
    try:
        return urllib.request.urlopen(urllib.request.Request(dl_url_clean(url), headers=hd), timeout=timeout)
    except http.client.InvalidURL:  # ليس انقطاع إنترنت: لا ينفع معه الانتظار
        raise StoreError("رابط التنزيل غير صالح. افتح الصفحة وابدأ التنزيل منها مرة أخرى.")
    except urllib.error.HTTPError as e:
        if e.code in (401, 403, 404, 410):
            raise DlLinkExpired("الخادم رفض الرابط (%d)" % e.code)
        if e.code in (408, 425, 429, 500, 502, 503, 504, 520, 521, 522, 523, 524):
            raise _DlRetry("HTTP %d" % e.code, busy=e.code in (429, 503))
        raise
    except (urllib.error.URLError, socket.timeout, TimeoutError, ConnectionError, http.client.HTTPException, OSError) as e:
        raise _DlRetry(str(e))


def _dl_validators(r):
    return {"etag": r.headers.get("ETag") or "", "lm": r.headers.get("Last-Modified") or ""}


def _dl_same_file(saved, size, val):
    """هل الملف على الخادم هو نفسه الذي بدأنا تنزيله؟"""
    if not saved or saved.get("size") != size:
        return False
    for k in ("etag", "lm"):
        if saved.get(k) and val.get(k) and saved[k] != val[k]:
            return False
    return True


def dl_part_done(tmp):
    """كم نُزّل فعلاً من ملف ‎.part‎ (المحجوز بحجمه الكامل يُقرأ تقدمه من ‎.part.json‎)."""
    try:
        with open(tmp + ".json", encoding="utf-8") as f:
            return sum(max(0, s[2] - s[0]) for s in json.load(f).get("segs") or [])
    except (OSError, ValueError, TypeError, IndexError):
        pass
    try:
        return os.path.getsize(tmp)
    except OSError:
        return 0


def dl_dir_done(adir):
    """ما نُزّل في مجلد التنزيل: الملفات المكتملة + ما تم من الجزئية (بلا ملفات التقدم)."""
    n = 0
    try:
        names = os.listdir(adir)
    except OSError:
        return 0
    for x in names:
        p = os.path.join(adir, x)
        if x.endswith(".part.json") or not os.path.isfile(p):
            continue
        n += dl_part_done(p) if x.endswith(".part") else os.path.getsize(p)
    return n


class _Seg:
    __slots__ = ("start", "end", "pos", "owner")

    def __init__(self, start, end, pos=None):
        self.start, self.end = start, end
        self.pos = start if pos is None else pos
        self.owner = None


def dl_engine_fetch(url, dest, progress=None, stop=None, headers=None, status=None, reject_html=False,
                    max_conn=None, sleep=None):
    """ينزّل url إلى dest. progress(تم، الكل)، status(نص أو None) لحالة مثل «بانتظار الإنترنت»،
    stop() ← True لإيقافه (يُحفظ التقدم ويُرفع DlStopped). يعيد dest."""
    sleep = sleep or time.sleep
    stop = stop or (lambda: False)
    os.makedirs(os.path.dirname(os.path.abspath(dest)), exist_ok=True)
    tmp, stp = dest + ".part", dest + ".part.json"
    say = status or (lambda t: None)
    t_last = time.time()
    tries = 0
    while True:  # الطلب الأول: الحجم، وهل يقبل الخادم الأجزاء
        if stop():
            raise DlStopped()
        try:
            r = _dl_open(url, headers, 0)
            break
        except _DlRetry as e:
            if time.time() - t_last > DL_GIVE_UP:
                raise StoreError("انقطع الاتصال بالخادم طويلاً (يمكنك استئناف التنزيل).")
            say("بانتظار الإنترنت")
            _dl_wait(DL_BACKOFF[min(tries, len(DL_BACKOFF) - 1)], stop, sleep)
            tries += 1
            print("dl retry:", e)
    say(None)
    if reject_html and (r.headers.get("Content-Type") or "").lower().startswith("text/html") \
            and not dest.lower().endswith((".html", ".htm")):
        r.close()
        raise DlHtmlInstead("وصلت صفحة ويب بدل الملف")
    val = _dl_validators(r)
    size = 0
    ranges = r.status == 206
    if ranges:
        m = re.search(r"/(\d+)\s*$", r.headers.get("Content-Range") or "")
        size = int(m.group(1)) if m else int(r.headers.get("Content-Length") or 0)  # 206 بلا Content-Range (طلبنا من 0)
        ranges = size > 0
    if not size:
        size = int(r.headers.get("Content-Length") or 0)
    if not ranges:
        return _dl_single(r, url, headers, tmp, stp, dest, size, progress, stop, say, sleep)
    try:
        with open(stp, encoding="utf-8") as f:
            saved = json.load(f)
    except (OSError, ValueError):
        saved = None
    segs = None
    if _dl_same_file(saved, size, val) and os.path.isfile(tmp) and os.path.getsize(tmp) == size:
        try:
            segs = [_Seg(int(a), int(b), int(p)) for a, b, p in saved["segs"]]
        except (KeyError, TypeError, ValueError):
            segs = None
    elif saved is None and os.path.isfile(tmp) and 0 < os.path.getsize(tmp) <= size:
        segs = [_Seg(0, size, os.path.getsize(tmp))]  # ملف جزئي من النسخ السابقة (اتصال واحد من البداية)
    elif saved is not None:
        print("dl: الملف تغيّر على الخادم، يبدأ من جديد", tmp)
    if segs is None:
        n = max(1, min(max_conn or DL_MAX_CONN, size // (2 * DL_MIN_SPLIT)))
        step = -(-size // n)
        segs = [_Seg(i * step, min(size, (i + 1) * step)) for i in range(n)]
        with open(tmp, "wb") as f:
            f.truncate(size)
    elif os.path.getsize(tmp) < size:
        with open(tmp, "r+b") as f:
            f.truncate(size)
    meta = {"url": url, "size": size, "etag": val["etag"], "lm": val["lm"]}
    return _dl_multi(r, url, headers, tmp, stp, dest, size, segs, meta, progress, stop, say, sleep,
                     max_conn or DL_MAX_CONN)


def _dl_wait(sec, stop, sleep):
    end = time.time() + sec
    while time.time() < end:
        if stop():
            raise DlStopped()
        sleep(min(0.25, max(0.0, end - time.time())))


def _dl_single(r, url, headers, tmp, stp, dest, size, progress, stop, say, sleep):
    """خادم لا يقبل الأجزاء: اتصال واحد من البداية، وعند الانقطاع يُعاد من البداية تلقائياً."""
    t_last, tries = time.time(), 0
    try:
        os.remove(stp)
    except OSError:
        pass
    while True:
        got = 0
        try:
            with r, open(tmp, "wb") as f:
                if progress:
                    progress(0, size)
                while True:
                    if stop():
                        raise DlStopped()
                    try:
                        chunk = r.read(DL_CHUNK)
                    except Exception as e:  # noqa — انقطاع في المنتصف
                        raise _DlRetry(str(e))
                    if not chunk:
                        break
                    f.write(chunk)
                    got += len(chunk)
                    t_last = time.time()
                    if progress:
                        progress(got, max(size, got))
            if size and got < size:
                raise _DlRetry("انقطع قبل الاكتمال")
            os.replace(tmp, dest)
            return dest
        except _DlRetry as e:
            print("dl single retry:", e)
            while True:
                if time.time() - t_last > DL_GIVE_UP:
                    raise StoreError("انقطع التنزيل قبل اكتماله (يمكنك استئنافه).")
                say("بانتظار الإنترنت")
                _dl_wait(DL_BACKOFF[min(tries, len(DL_BACKOFF) - 1)], stop, sleep)
                tries += 1
                try:
                    r = _dl_open(url, headers)
                    break
                except _DlRetry:
                    continue
            say(None)


def _dl_multi(first, url, headers, tmp, stp, dest, size, segs, meta, progress, stop, say, sleep, max_conn):
    lock = threading.Lock()
    sh = {"limit": max_conn, "active": 0, "err": None, "t_data": time.time(), "fails": 0, "stop": False, "user_stop": False,
          "first": first}

    def done_bytes():
        return sum(s.pos - s.start for s in segs)

    def save():
        with lock:
            data = dict(meta, segs=[[s.start, s.end, s.pos] for s in segs])
        tmpj = stp + ".tmp"
        try:
            with open(tmpj, "w", encoding="utf-8") as f:
                json.dump(data, f)
            os.replace(tmpj, stp)
        except OSError as e:
            print("dl save:", e)

    def claim(me):
        """جزء لم يأخذه أحد، أو نصف أكبر جزء باقٍ (التقسيم المتحرك)."""
        with lock:
            for s in segs:
                if s.owner is None and s.pos < s.end:
                    s.owner = me
                    return s
            big = max((s for s in segs if s.owner is not None), key=lambda s: s.end - s.pos, default=None)
            if big is None or big.end - big.pos < 2 * DL_MIN_SPLIT:
                return None
            mid = big.pos + (big.end - big.pos) // 2
            ns = _Seg(mid, big.end)
            big.end = mid
            ns.owner = me
            segs.append(ns)
            segs.sort(key=lambda s: s.start)
            return ns

    def pull(s, r):
        if r is None:
            r = _dl_open(url, headers, s.pos, s.end)
        with r:
            if r.status != 206:
                raise StoreError("الخادم توقف عن قبول التنزيل على أجزاء.")
            m = re.match(r"\s*bytes\s+(\d+)-", r.headers.get("Content-Range") or "")
            if m and int(m.group(1)) != s.pos:
                raise _DlRetry("جزء غير المطلوب")
            with open(tmp, "r+b") as f:
                f.seek(s.pos)
                while True:
                    if sh["stop"] or sh["err"] is not None:
                        return
                    if stop():
                        sh["stop"] = sh["user_stop"] = True
                        return
                    with lock:
                        want = s.end - s.pos
                    if want <= 0:
                        return
                    try:
                        chunk = r.read(min(DL_CHUNK, want))
                    except Exception as e:  # noqa — انقطاع أو مهلة في المنتصف
                        raise _DlRetry(str(e))
                    if not chunk:
                        raise _DlRetry("انقطع الاتصال")
                    f.write(chunk)
                    with lock:
                        s.pos += len(chunk)
                        sh["t_data"] = time.time()
                        sh["fails"] = 0
                    if progress:
                        progress(done_bytes(), size)

    def worker(me):
        tries = 0
        try:
            while not sh["stop"] and sh["err"] is None:
                with lock:
                    if sh["active"] > sh["limit"]:
                        return
                s = claim(me)
                if s is None:
                    return
                r = None
                with lock:
                    if sh["first"] is not None and s.pos == 0:
                        r, sh["first"] = sh["first"], None
                try:
                    pull(s, r)
                    tries = 0
                except _DlRetry as e:
                    with lock:
                        s.owner = None
                        sh["fails"] += 1
                        if e.busy and sh["active"] > 1:  # الخادم لا يريد هذا الاتصال: نقلل ولا نعيد المحاولة به
                            sh["limit"] = max(1, sh["active"] - 1)
                            print("dl: الخادم رفض اتصالاً إضافياً، الحد الآن", sh["limit"])
                            return
                    try:
                        _dl_wait(DL_BACKOFF[min(tries, len(DL_BACKOFF) - 1)], lambda: sh["stop"], sleep)
                    except DlStopped:
                        return
                    tries += 1
                    continue
                except Exception as e:  # noqa — رابط منتهٍ أو خطأ لا يفيد معه التكرار
                    with lock:
                        s.owner = None
                        if sh["err"] is None:
                            sh["err"] = e
                    return
                with lock:
                    s.owner = None
        finally:
            with lock:
                sh["active"] -= 1

    threads = []

    def spawn():
        with lock:
            if sh["active"] >= sh["limit"]:
                return False
            if not any(s.owner is None and s.pos < s.end for s in segs) and \
                    not any(s.owner is not None and s.end - s.pos >= 2 * DL_MIN_SPLIT for s in segs):
                return False
            sh["active"] += 1
        t = threading.Thread(target=worker, args=(len(threads) + 1,), daemon=True)
        threads.append(t)
        t.start()
        return True

    if first is not None and not any(s.start == 0 and s.pos == 0 for s in segs):
        first.close()
        sh["first"] = None
    t_save = 0.0
    waiting = False
    try:
        while True:
            if sh["user_stop"] or stop():
                sh["stop"] = True
                raise DlStopped()
            if sh["err"] is not None:
                raise sh["err"]
            with lock:
                left = sum(max(0, s.end - s.pos) for s in segs)
            if left == 0:
                break
            spawn()
            if progress:
                progress(done_bytes(), size)
            idle = time.time() - sh["t_data"]
            if idle > DL_GIVE_UP:
                raise StoreError("انقطع الاتصال بالخادم طويلاً (يمكنك استئناف التنزيل).")
            now_wait = sh["fails"] > 0 and idle > 8
            if now_wait != waiting:
                waiting = now_wait
                say("بانتظار الإنترنت" if waiting else None)
            if time.time() - t_save > DL_SAVE_EVERY:
                save()
                t_save = time.time()
            sleep(0.2)
    finally:
        sh["stop"] = True
        t_end = time.time() + 3  # اتصال معلّق قد يبقى حتى مهلته: لا ننتظره (المحفوظ لا يزيد عمّا كُتب فعلاً)
        for t in threads:
            t.join(timeout=max(0.0, t_end - time.time()))
        if sh["first"] is not None:
            try:
                sh["first"].close()
            except Exception:  # noqa
                pass
        if any(s.pos < s.end for s in segs):
            save()
        if waiting:
            say(None)
    if progress:
        progress(size, size)
    if os.path.getsize(tmp) != size:
        raise StoreError("حجم الملف المنزّل غير صحيح.")
    os.replace(tmp, dest)
    try:
        os.remove(stp)
    except OSError:
        pass
    return dest


def dl_archive_broken(path):
    """هل الأرشيف المحمّل تالف؟ zip: فحص CRC لكل ملف. 7z / rar: التوقيع. غير ذلك: لا يُفحص."""
    import zipfile
    import zlib
    try:
        with open(path, "rb") as f:
            head = f.read(8)
    except OSError:
        return True
    low = path.lower()
    if head[:2] == b"PK" or low.endswith(".zip"):
        try:
            with zipfile.ZipFile(path) as z:
                return z.testzip() is not None
        except (zipfile.BadZipFile, zlib.error, EOFError, OSError):
            return True
        except Exception:  # noqa — ضغط لا يعرفه بايثون (deflate64 …): لا نحكم عليه
            return False
    if low.endswith(".7z"):
        return head[:6] != b"7z\xbc\xaf\x27\x1c"
    if low.endswith(".rar") and not re.search(r"\.part(?!0*1\.)\d+\.rar$", low):
        return not head.startswith(b"Rar!\x1a\x07")
    return False
