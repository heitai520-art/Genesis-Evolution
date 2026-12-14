"""Explicit offline snapshot for a trusted, ordinary Git checkout."""
import hashlib
import os
from pathlib import Path
import re
import stat
import subprocess
import threading


def _directory(path):
    info = path.lstat()
    if not stat.S_ISDIR(info.st_mode) or getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT:
        raise ValueError


def _git(directory, *args, cap, request=b""):
    # Do not search the project directory for executables, or inherit Git redirects.
    project = Path.cwd().resolve()
    def outside(path):
        resolved = path.resolve()
        return not (resolved.is_relative_to(project) or resolved.is_relative_to(directory.parent))

    bins = [x for x in os.get_exec_path() if os.path.isabs(x) and outside(Path(x))]
    candidates = [Path(x) / ("git.exe" if os.name == "nt" else "git") for x in bins]
    git = next((p for p in candidates if p.is_file() and outside(p)
                and not p.is_symlink() and not getattr(p.lstat(), "st_file_attributes", 0)
                & stat.FILE_ATTRIBUTE_REPARSE_POINT and os.access(p, os.X_OK)), None)
    if not git:
        raise ValueError
    env = {k:v for k,v in os.environ.items() if k.upper() in
           {"SYSTEMROOT","WINDIR","TEMP","TMP","PATHEXT","COMSPEC"}}
    env.update(PATH=os.pathsep.join(bins), GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull,
               GIT_TERMINAL_PROMPT="0", GIT_ALLOW_PROTOCOL="", GIT_OPTIONAL_LOCKS="0",
               GIT_NO_LAZY_FETCH="1", GIT_NO_REPLACE_OBJECTS="1")
    cmd = [str(git),"--no-pager","--no-replace-objects","--no-lazy-fetch",
           "--git-dir="+str(directory),"-c","core.fsmonitor=false","-c","core.hooksPath="+os.devnull,
           "-c","protocol.allow=never",*args]
    with subprocess.Popen(cmd, cwd=git.parent, env=env, stdin=subprocess.PIPE,
                          stdout=subprocess.PIPE, stderr=subprocess.DEVNULL) as proc:
        def send():
            try:
                with proc.stdin:
                    proc.stdin.write(request)
            except OSError:
                pass

        writer = threading.Thread(target=send, daemon=True)
        timer = threading.Timer(15, proc.kill)
        timer.start()
        writer.start()
        try:
            result = proc.stdout.read(cap + 1)
            if len(result) > cap or proc.wait() != 0:
                raise ValueError
            return result
        finally:
            timer.cancel()
            if proc.poll() is None:
                proc.kill()
            writer.join()


def load(root, files):
    directory = root / ".git"
    for folder in (directory, directory/"objects", directory/"objects"/"info",
                   directory/"objects"/"pack", directory/"refs"):
        _directory(folder)
    for unsupported in ("objects/info/alternates","objects/info/http-alternates","commondir"):
        if os.path.lexists(directory/unsupported):
            raise ValueError
    commit = _git(directory, "rev-parse","--verify","HEAD^{commit}", cap=96).strip()
    if not re.fullmatch(rb"[a-f0-9]{40}(?:[a-f0-9]{24})?",commit):
        raise ValueError
    tree = _git(directory, "ls-tree","-rzl","--full-tree",commit.decode(),cap=4*1024*1024)
    if tree.count(b"\0") > 10000:
        raise OverflowError
    allowed = set(files)
    selected = {}
    total = 0
    for line in tree.split(b"\0"):
        if not line:
            continue
        header, raw = line.split(b"\t",1)
        mode, kind, oid, size = header.split()
        if mode not in (b"100644",b"100755") or kind != b"blob":
            continue
        name = raw.decode("utf8","surrogateescape")
        if name not in allowed or int(size)>256*1024:
            continue
        if name in selected or not re.fullmatch(rb"[a-f0-9]+",oid) or len(oid)!=len(commit):
            raise ValueError
        total += int(size)
        if total>16*1024*1024 or len(selected)>=1000:
            raise OverflowError
        selected[name] = (oid,int(size))
    blobs = {}
    if selected:
        request = b"".join(oid+b"\n" for oid,_ in selected.values())
        data = _git(directory, "cat-file","--batch",cap=total+100*len(selected),request=request)
        offset = 0
        for name,(oid,size) in selected.items():
            header = oid+b" blob "+str(size).encode()+b"\n"
            if not data.startswith(header,offset):
                raise ValueError
            offset += len(header)
            blob = data[offset:offset+size]
            offset += size
            digest = hashlib.new("sha1" if len(oid)==40 else "sha256")
            digest.update(b"blob "+str(size).encode()+b"\0"+blob)
            if digest.hexdigest().encode()!=oid or data[offset:offset+1]!=b"\n":
                raise ValueError
            offset += 1
            blobs[name] = blob
        if offset != len(data):
            raise ValueError
    return commit.decode(), blobs
