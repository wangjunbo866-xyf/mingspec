"""Project-local SQLite persistence for Ming Index. No Markdown parsing here."""

from contextlib import ExitStack, closing, contextmanager, nullcontext
import hashlib
import json
import os
from pathlib import Path, PureWindowsPath
import sqlite3
import stat
import tempfile
import time


CONFIG = '.ming-index.local.json'
DEFAULT = '.cache/ming-index'
DATABASE = 'index.sqlite'
TIMEOUT = 2.0
# Several scopes can need a full source recheck on a slow mounted filesystem.
# Queue cooperating processes separately from SQLite's short busy timeout.
DIRECTORY_TIMEOUT = 15.0


class PublishedByPeer(Exception):
    """Another process published a different configuration during activation."""


class SearchError(Exception):
    def __init__(self, code, message, path=None):
        self.code = code
        self.path = str(path) if path else None
        super().__init__(message)


def invalid(path, reason):
    raise SearchError('INDEX_ERROR', reason, path)


def json_text(obj):
    return json.dumps(obj, ensure_ascii=False, separators=(',', ':'))


def fingerprint(value):
    return hashlib.sha256(value.encode('utf-8')).hexdigest()


def info(path):
    try:
        return path.lstat()
    except FileNotFoundError:
        return None


def single_file(path, metadata):
    if not stat.S_ISREG(metadata.st_mode) or metadata.st_nlink != 1:
        invalid(path, '缓存文件必须是独占的普通文件，不能使用符号链接或共享硬链接')


def directory_name(name):
    if not isinstance(name, str) or not name.strip() or '\0' in name:
        invalid(CONFIG, '缓存相对目录无效')
    path = Path(name)
    if (not path.parts or PureWindowsPath(name).anchor or '..' in path.parts
            or path.parts[0].lower() in ('.git', 'mingspec', CONFIG)):
        invalid(name, '需要项目内独立的缓存子目录，不能使用项目根、.git、mingspec 或上级目录')
    return path.as_posix()


def read_config(root):
    path = root / CONFIG
    metadata = info(path)
    if metadata is None:
        return None
    deadline = time.monotonic() + 0.25
    while metadata.st_nlink == 2 and time.monotonic() < deadline:
        time.sleep(0.01)
        metadata = path.lstat()
    if metadata.st_nlink != 1:
        invalid(CONFIG, '配置存在多个链接，请核对发布进程、配置归属和残留临时文件')
    single_file(path, metadata)

    def unique_keys(pairs):
        if len(pairs) != len(dict(pairs)):
            raise ValueError('启用配置字段重复')
        return dict(pairs)

    try:
        contents = json.loads(path.read_text(encoding='utf-8'), object_pairs_hook=unique_keys)
    except ValueError as exc:
        invalid(CONFIG, f'读取启用配置失败：{exc}')
    if (not isinstance(contents, dict) or set(contents) != {'root', 'cache_dir'}
            or contents['root'] != str(root)):
        invalid(CONFIG, '启用配置损坏或属于其他项目')
    return directory_name(contents['cache_dir'])


def cache_folder(root, directory):
    folder = root
    for component in Path(directory).parts:
        folder = folder / component
        metadata = info(folder)
        if metadata is None:
            return None
        if not stat.S_ISDIR(metadata.st_mode):
            invalid(folder, '缓存路径含符号链接或不是目录')
    return folder


def database_exists(root, directory, *, locked=False):
    """Validate each component before looking inside it, including sidecars."""
    folder = cache_folder(root, directory)
    if folder is None:
        return False
    # This product uses rollback journals, never WAL. Opening SQLite with
    # arbitrary sidecars can remove files that do not belong to the index.
    journal = DATABASE + '-journal'
    names = set()
    for entry in folder.iterdir():
        metadata = info(entry)
        if metadata is None:  # A concurrent transaction removed its journal.
            continue
        if entry.name not in (DATABASE, journal):
            invalid(entry, '缓存目录不能有其他文件或子目录')
        single_file(entry, metadata)
        names.add(entry.name)
    if names and DATABASE not in names:
        invalid(folder, '缓存目录中存在无主的 SQLite 事务文件')
    if journal in names:
        if not locked:
            # Let a known writer finish, then check all paths again. An orphan
            # journal still has only the normal timeout and is never opened.
            with directory_lock(folder, exclusive=False):
                return database_exists(root, directory, locked=True)
        deadline = time.monotonic() + TIMEOUT
        while info(folder / journal) is not None:
            if time.monotonic() >= deadline:
                invalid(folder / journal, '事务文件持续存在，请核对写入进程和文件归属')
            time.sleep(0.02)
    return DATABASE in names


@contextmanager
def directory_lock(folder, exclusive, *, deadline=None, shared_if=None):
    """Coordinate creation on the root and refreshes on the cache directory.

    Always acquire in that order. Yield the mode actually acquired. Only
    project creation may fall back to a shared lock to recheck a peer's work.
    """
    if os.name != 'posix':
        # On systems without flock, still use exclusive file creation and
        # no-replace publication. Never remove a database of uncertain use.
        yield exclusive
        return
    import fcntl
    fd = os.open(folder, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        if deadline is None:
            deadline = time.monotonic() + DIRECTORY_TIMEOUT
        while True:
            try:
                operation = fcntl.LOCK_EX if exclusive else fcntl.LOCK_SH
                fcntl.flock(fd, operation | fcntl.LOCK_NB)
                break
            except BlockingIOError:
                if time.monotonic() >= deadline:
                    invalid(folder, '等待索引启用、重建或并发刷新超时')
                # Don't rejoin readers on every miss. Overlapping shared
                # checks on a slow volume can keep every creator locked out.
                if exclusive and shared_if is not None and shared_if():
                    exclusive = False
                time.sleep(0.02)
        yield exclusive
    finally:
        os.close(fd)


def same_file(path, original):
    current = info(path)
    return current is not None and os.path.samestat(current, original)


def publish(root, directory):
    """Publish a complete config without ever replacing an existing name."""
    target = root / CONFIG
    stream = tempfile.NamedTemporaryFile(mode='w', encoding='utf-8', dir=root,
                                         prefix=CONFIG + '.', suffix='.tmp', delete=False)
    temporary = Path(stream.name)
    identity = os.fstat(stream.fileno())
    try:
        with stream:
            stream.write(json_text(dict(root=str(root), cache_dir=directory)) + '\n')
            stream.flush()
            os.fsync(stream.fileno())
        try:
            if not same_file(temporary, identity):
                invalid(CONFIG, '启用配置的临时文件已改变')
            os.link(stream.name, target)
        except FileExistsError:
            if read_config(root) != directory:
                raise PublishedByPeer from None
        except OSError as exc:
            invalid(CONFIG, f'无法独占发布启用配置：{exc}')
    finally:
        if same_file(temporary, identity):
            temporary.unlink()


@contextmanager
def create_database(root, directory, activating):
    """Clean up only exclusively created, unclaimed paths under the project lock."""
    made = []
    identity = None
    folder = root
    path = root / directory / DATABASE
    try:
        for component in Path(directory).parts:
            folder = folder / component
            try:
                folder.mkdir(mode=0o700)
                made.append((folder, folder.lstat()))
            except FileExistsError:
                if not stat.S_ISDIR(folder.lstat().st_mode):
                    invalid(folder, '创建缓存目录时路径发生变化')
        if database_exists(root, directory):
            invalid(path, '建库时出现其他数据库，请重试')
        fd = os.open(path, os.O_CREAT | os.O_EXCL | os.O_RDWR, 0o600)
        try:
            identity = os.fstat(fd)
        finally:
            os.close(fd)
        yield
    except BaseException:
        try:
            if (os.name == 'posix' and identity and database_exists(root, directory)
                    and same_file(path, identity)
                    and (not activating or read_config(root) != directory)):
                path.unlink()
            for item, owner in reversed(made):
                if same_file(item, owner):
                    item.rmdir()
        except (OSError, SearchError):
            # Changed identity, another owner or a nonempty directory: preserve.
            pass
        raise


SCHEMA = (
    'CREATE TABLE project (root TEXT, directory TEXT, format INTEGER)',
    '''CREATE TABLE documents (
        path TEXT, role TEXT, digest TEXT, version INTEGER, parsed TEXT, checksum TEXT,
        PRIMARY KEY(path, role, digest, version))''',
    '''CREATE TABLE sources (
        scope TEXT, path TEXT, role TEXT, digest TEXT, version INTEGER,
        PRIMARY KEY(scope, path, role))''',
    'CREATE TABLE manifests (scope TEXT PRIMARY KEY, snapshot TEXT, checksum TEXT)',
    '''CREATE TABLE owners (
        scope TEXT, owner TEXT, signature TEXT, PRIMARY KEY(scope, owner))''',
    '''CREATE TABLE entries (
        scope TEXT, owner TEXT, domain TEXT, module TEXT, patch TEXT,
        searchable TEXT, aliases TEXT, item TEXT)''',
    'CREATE INDEX by_owner ON entries(scope, owner)',
)


def insert_group(db, scope, owner, entries):
    for entry in entries:
        item = entry.copy()
        aliases = item.pop('aliases', [])
        body = item.pop('body')
        searchable = '\0'.join([item['id'] or '', item['title'], body]).casefold()
        db.execute('INSERT INTO entries VALUES (?,?,?,?,?,?,?,?)',
                   (scope, owner, item.get('domain_id'), item.get('module_id'),
                    item.get('patch'), searchable, json_text(aliases), json_text(item)))


def scope_checksum(db, scope, snapshot):
    """Cover actual SQL values before using a filter, including zero-hit queries.

    SQLite's page checks alone cannot detect changed titles, search keys or
    dropped rows. Document payloads have their own checksum checked on reuse.
    """
    if not isinstance(snapshot, str):
        invalid(DATABASE, '缓存快照损坏')
    checksum = hashlib.sha256(snapshot.encode('utf-8'))
    for query in (
        '''SELECT s.*, d.checksum FROM sources s LEFT JOIN documents d
           USING(path, role, digest, version) WHERE scope=? ORDER BY s.path, s.role''',
        'SELECT * FROM owners WHERE scope=? ORDER BY owner',
        'SELECT * FROM entries WHERE scope=? ORDER BY owner, rowid',
    ):
        for row in db.execute(query, (scope,)):
            if any(isinstance(value, bytes) for value in row):
                invalid(DATABASE, '缓存列类型无效')
            checksum.update(json_text(row).encode('utf-8'))
    return checksum.hexdigest()


def matches(db, scope, snapshot):
    """Check the manifest and the rows used for this query in one transaction."""
    manifest = db.execute('SELECT snapshot, checksum FROM manifests WHERE scope=?',
                          (scope,)).fetchone()
    if manifest is None:
        # A never-indexed scope has no private rows. Shared documents may
        # belong to other scopes, but orphan signatures could skip a rebuild.
        if not any(db.execute(f'SELECT 1 FROM {table} WHERE scope=? LIMIT 1', (scope,)).fetchone()
                   for table in ('sources', 'owners', 'entries')):
            return False
    elif manifest[1] == scope_checksum(db, scope, manifest[0]):
        return manifest[0] == snapshot
    raise SearchError('INDEX_ERROR', '索引条目损坏，无法确认本次命中', DATABASE)


def synchronize(db, scope, snapshot, version, parsed, groups):
    """Read this scope's committed baseline *after* taking the SQLite write lock."""
    previous = set(db.execute('SELECT path, role, digest, version FROM sources WHERE scope=?',
                              (scope,)))
    # A context scan shares the original search parsers but also has its own
    # versioned detail records. Both use the existing four-column key.
    current = set(parsed)
    for path, role, _, _ in previous - current:
        db.execute('DELETE FROM sources WHERE scope=? AND path=? AND role=?', (scope, path, role))
    for key in current - previous:
        raw = json_text(parsed[key])
        db.execute('INSERT OR IGNORE INTO documents VALUES (?,?,?,?,?,?)',
                   (*key, raw, fingerprint(raw)))
        db.execute('INSERT INTO sources VALUES (?,?,?,?,?)', (scope, *key))
    # Old versions are retained as long as another scope still uses them.
    if previous - current:
        db.execute('''DELETE FROM documents WHERE NOT EXISTS (
            SELECT 1 FROM sources s WHERE s.path=documents.path AND s.role=documents.role
            AND s.digest=documents.digest AND s.version=documents.version)''')

    # Associations can change even when an owner's Markdown hasn't changed,
    # for example a patch revision inherited by tasks, or its task count.
    owners = dict(db.execute('SELECT owner, signature FROM owners WHERE scope=?', (scope,)))
    for owner in owners.keys() | groups.keys():
        entries = groups.get(owner, [])
        signature = fingerprint(json_text([version, entries]))
        if owners.get(owner) == signature:
            continue
        if owner in owners:
            db.execute('DELETE FROM entries WHERE scope=? AND owner=?', (scope, owner))
            db.execute('DELETE FROM owners WHERE scope=? AND owner=?', (scope, owner))
        if entries:
            db.execute('INSERT INTO owners VALUES (?,?,?)', (scope, owner, signature))
            insert_group(db, scope, owner, entries)
    db.execute('INSERT OR REPLACE INTO manifests VALUES (?,?,?)',
               (scope, snapshot, scope_checksum(db, scope, snapshot)))


class Store:
    def __init__(self, root, directory, version, activating=False):
        self.root, self.directory = root, directory
        self.version = version
        self.activating = activating
        self.path = root / directory / DATABASE if directory else None
        self.reader = None

    def connect(self, mode, *, new=False):
        if self.path and not new:
            # SQLite may create WAL and SHM files even for a mode=ro open.
            # The read/write version bytes of our rollback-mode files are 1.
            with self.path.open('rb') as stream:
                header = stream.read(20)
            if not header.startswith(b'SQLite format 3\0') or header[18:20] != b'\1\1':
                invalid(self.path, '数据库文件损坏或日志模式不受支持')
        uri = self.path.as_uri() + '?mode=' + mode if self.path else ':memory:'
        db = sqlite3.connect(uri, uri=True, timeout=TIMEOUT, isolation_level=None)
        try:
            db.execute('PRAGMA temp_store=MEMORY')
            if self.path and mode == 'rw':
                # Spilling dirty pages can hold an exclusive lock through the
                # source recheck and block lookups already in progress. Defer
                # these writes until commit, keeping the rollback journal.
                db.execute('PRAGMA cache_spill=OFF')
            return db
        except Exception:
            db.close()
            raise

    def verify(self, db):
        if db.execute('SELECT * FROM project').fetchall() != [(str(self.root), self.directory, 1)]:
            invalid(self.path, 'SQLite 归属或格式不符')
        if db.execute('PRAGMA quick_check(1)').fetchone() != ('ok',):
            invalid(self.path, 'SQLite 完整性检查失败')

    def lookup(self, path, role, digest, version):
        if self.reader is not None:
            row = self.reader.execute(
                'SELECT parsed, checksum FROM documents WHERE path=? AND role=? AND digest=? AND version=?',
                (path, role, digest, version)).fetchone()
            if row:
                if not isinstance(row[0], str) or fingerprint(row[0]) != row[1]:
                    invalid(self.path, '缓存记录损坏')
                return json.loads(row[0])
        return None

    def check_cache(self, *, locked=False):
        if not database_exists(self.root, self.directory, locked=locked):
            invalid(self.path, '查询前缓存已消失')
        # Ordinary queries still require a usable, writable cache on hits.
        for target in (self.path, self.path.parent):
            if not os.access(target, os.W_OK):
                invalid(target, 'SQLite 缓存或事务目录不可写')

    @contextmanager
    def transaction(self, scope, snapshot, new):
        if not new:
            with closing(self.connect('ro')) as db, db:
                db.execute('BEGIN')
                self.verify(db)
                if matches(db, scope, snapshot):
                    yield db, False
                    return

        # Never upgrade a read transaction. Another process may be committing
        # this scope while we wait, so check the baseline again under the lock.
        queue = nullcontext() if new else directory_lock(self.path.parent, exclusive=True)
        with queue:
            if not new:
                self.check_cache(locked=True)
            with closing(self.connect('rw', new=new)) as db, db:
                db.execute('BEGIN IMMEDIATE')
                if new:
                    for statement in SCHEMA:
                        db.execute(statement)
                    db.execute('INSERT INTO project VALUES (?,?,1)', (str(self.root), self.directory))
                else:
                    self.verify(db)
                yield db, new or not matches(db, scope, snapshot)

    @contextmanager
    def query(self, scope, snapshot, parsed, groups, recheck):
        new = self.reader is None
        if self.reader:
            self.reader.close()
            self.reader = None
        with ExitStack() as stack:
            if self.path:
                if new:
                    stack.enter_context(create_database(self.root, self.directory, self.activating))
                self.check_cache()
            with self.transaction(scope, snapshot, new) as (db, changed):
                if changed:
                    synchronize(db, scope, snapshot, self.version, parsed, groups)
                yield db
                # Changes must roll back on a failed source check. Hits can
                # release SQLite before the potentially slow Markdown scan.
                if changed:
                    recheck()
            if not changed:
                recheck()
            if self.activating:
                publish(self.root, self.directory)


@contextmanager
def open_store(root, args, version):
    if args.read_only:
        yield Store(root, None, version)
        return

    def peer_progress():
        # Unlocked hints only. Revalidate configuration, path and database
        # under the project lock before using anything a peer has created.
        if not configured:
            return info(root / CONFIG) is not None
        folder = cache_folder(root, configured)
        return folder is not None and info(folder / DATABASE) is not None

    with ExitStack() as stack:
        # Even --enable-cache can reuse an enabled project under a shared
        # lock. Upgrade only for creation, and return to a shared lock if a
        # peer finished first. Re-read the configuration after every handoff.
        deadline = time.monotonic() + DIRECTORY_TIMEOUT
        creating = False
        configured = None
        while True:
            exclusive = stack.enter_context(directory_lock(
                root, creating, deadline=deadline, shared_if=peer_progress))
            configured = read_config(root)
            if not configured and not args.enable_cache:
                if getattr(args, 'action', None) == 'preview':
                    raise SearchError('INDEX_NOT_ENABLED',
                                      '预览需要已启用的项目索引，请获准后先用 index search --root DIR --enable-cache')
                enable = '--enable-cache'
                if getattr(args, 'action', None) == 'context':
                    enable = 'index search ' + enable
                raise SearchError('INDEX_NOT_ENABLED', f'未启用索引，请获准后使用 {enable} 或仅本次用 --read-only')
            directory = directory_name(args.cache_dir or configured or DEFAULT)
            if configured and configured != directory:
                invalid(CONFIG, '项目已启用其他缓存目录')
            exists = database_exists(root, directory)
            creating = not configured or not exists
            if creating == exclusive:
                break
            stack.close()
            if time.monotonic() >= deadline:
                invalid(root, '等待索引启用或重建超时，请重试')
        store = Store(root, directory, version, activating=not configured)
        try:
            if exists:
                store.reader = stack.enter_context(closing(store.connect('ro')))
                store.verify(store.reader)
            yield store
        except sqlite3.Error as exc:
            invalid(store.path, f'SQLite 读取或事务失败：{exc}')
