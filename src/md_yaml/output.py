"""結果の出し先。標準出力、-o・-a のファイル、-i の書き込み。

結果を作り終えてから開くので、途中で失敗しても、出し先のファイルは変わらない。
"""
import os
import sys

from .document import Fail, UsageFail


def add_options(p):
    """4 つのコマンドに共通の、出し先の引数を足す。"""
    p.add_argument("-o", dest="out", metavar="FILE", help="FILE に書く。すでにあるときは、上書きするかを聞きます")
    p.add_argument("-a", dest="append", metavar="FILE", help="FILE の最後に足す。なければ新しく作ります")
    p.add_argument("-y", dest="yes", action="store_true", help="-o で、聞かずに上書きする")


def check(a, inputs):
    """引数の組み合わせと、出し先が入力と同じファイルでないことを確かめる。"""
    if a.out is not None and a.append is not None:
        raise UsageFail("-o と -a は併用できない")
    if a.yes and a.out is None:
        raise UsageFail("-y は -o と一緒に使う")
    target = a.out if a.out is not None else a.append
    if target is None:
        return
    if getattr(a, "inplace", False):
        raise UsageFail("-i と -o・-a は併用できない")
    if not target:
        raise UsageFail("出力先のファイル名が空")
    if target == "-" or not os.path.exists(target):
        return
    for path in inputs:
        if _same(path, target):
            raise UsageFail(f"出力先が入力と同じファイル: {target}（別の名前にする）")


def _same(path, target):
    """入力 path（- は標準入力）と出力先 target が、同じファイルか。"""
    try:
        if path == "-":  # md-yaml.py show - -o in.md < in.md も断る
            return os.path.samestat(os.fstat(0), os.stat(target))
        return os.path.exists(path) and os.path.samefile(path, target)
    except OSError:
        return False


def emit(a, text):
    """結果を、指定の出し先に書く。どこに書いても、同じバイトになる。"""
    data = text.encode("utf-8")
    target = a.out if a.out is not None else a.append
    if target in (None, "-"):
        if sys.stdout is None:  # md-yaml.py toc in.md >&- など
            raise Fail("標準出力が閉じている")
        sys.stdout.buffer.write(data)
        return
    try:
        if a.out is None:
            _append(target, data)
        else:
            _overwrite(target, data, a.yes)
    except OSError as e:
        raise Fail(f"書けないファイル: {target}（{e.strerror}）")


def _append(path, data):
    """最後に足す。前の中身が改行で終わらないときは、改行を 1 つ足してつなぐ。"""
    if data and os.path.isfile(path) and os.path.getsize(path) and os.access(path, os.R_OK):
        with open(path, "rb") as f:
            f.seek(-1, os.SEEK_END)
            if f.read(1) != b"\n":
                data = b"\n" + data
    with open(path, "ab") as f:
        f.write(data)


def _overwrite(path, data, yes):
    """新しく書く。普通のファイルがすでにあるときは、許しを得てから置き換える。"""
    if not os.path.exists(path):
        with open(os.path.realpath(path), "xb") as f:
            f.write(data)
        return
    if not os.path.isfile(path):  # /dev/null など。フォルダなら、ここで OSError になる
        with open(path, "wb") as f:
            f.write(data)
        return
    _writable(path)  # 書けないファイルは、聞く前にここで止まる
    if not yes:
        _confirm(path)
    write_atomic(path, data)


def _writable(path):
    """書き込めないファイル（読み取り専用など）なら OSError。"""
    with open(path, "ab"):
        pass


def _confirm(path):
    """上書きしてよいかを端末で聞く。よいと答えなければ Fail。"""
    if not (sys.stdin.isatty() and sys.stderr.isatty()):
        raise Fail(f"すでにあるファイル: {path}（上書きするなら -y を付ける）")
    print(f"md-yaml: {path} はすでにあります。上書きしますか [y/N] ", end="", file=sys.stderr, flush=True)
    try:
        reply = sys.stdin.readline()
    except (KeyboardInterrupt, UnicodeDecodeError):
        reply = ""
    if reply.strip().lower() not in ("y", "yes"):
        raise Fail("書かずに終わりました")


def replace_file(path, data):
    """-i の書き込み。書けないときは「書けないファイル」の Fail にする。"""
    try:
        _writable(path)
        write_atomic(path, data)
    except OSError as e:
        raise Fail(f"書けないファイル: {path}（{e.strerror}）")


def write_atomic(path, data):
    """権限と symlink を保って、同じフォルダの新しい一時ファイル経由で書き換える。

    hard link のあるファイルは、リンクを保つため、その場で書き換える（-a と同じ）。
    """
    real = os.path.realpath(path)
    st = os.stat(real)
    if st.st_nlink > 1:
        with open(real, "wb") as f:
            f.write(data)
        return
    fd, tmp = _new_temp(real)
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(data)
        os.chmod(tmp, st.st_mode & 0o7777)
        os.replace(tmp, real)
    finally:
        if os.path.exists(tmp):
            os.remove(tmp)


def _new_temp(real):
    """利用者のファイルと重ならない一時ファイルを作り、(fd, パス) を返す。"""
    base = os.path.join(os.path.dirname(real), "." + os.path.basename(real) + ".md-yaml")
    for n in range(100):
        tmp = f"{base}.{os.getpid()}.{n}.tmp"
        try:
            return os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), tmp
        except FileExistsError:
            continue
    raise FileExistsError(f"一時ファイルを作れない: {base}")
