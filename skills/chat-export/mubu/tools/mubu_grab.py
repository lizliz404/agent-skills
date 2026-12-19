#!/usr/bin/env python3
"""从本机 Chrome/Chromium 配置里取出 mubu.com 的 Jwt-Token，写入 ~/.mubu_token。

只读浏览器数据，不联网、不上传。用法: python3 /tmp/mubu_grab.py [profile_dir]
"""
import glob
import hashlib
import json
import os
import shutil
import sqlite3
import sys
import tempfile
import time
from pathlib import Path

import plyvel
from Crypto.Cipher import AES

HOME = Path.home()
CANDIDATES = []
for root in ("google-chrome", "chromium", "BraveSoftware/Brave-Browser", "microsoft-edge"):
    CANDIDATES += sorted(glob.glob(str(HOME / ".config" / root / "*")))
CANDIDATES = [c for c in CANDIDATES if Path(c, "Local Storage", "leveldb").is_dir()]

PW = b"E77wGmyV+ZqearL8fA9Aag=="  # chrome_libsecret_os_crypt_password_v2 / Chrome Safe Storage
KEY = hashlib.pbkdf2_hmac("sha1", PW, b"saltysalt", 1, 16)
IV = b" " * 16


def unhost(d, host):
    """v10/v11 cookie 明文 = 32 字节 host_key 校验 + 值"""
    body = d[:-d[-1]]
    if host.encode() in body[:40]:
        return body[32:]
    return body


def from_cookies(profile):
    src = Path(profile, "Cookies")
    if not src.exists():
        return None
    tmp = Path(tempfile.mkdtemp(), "ck.db")
    shutil.copy(src, tmp)
    try:
        con = sqlite3.connect(tmp)
        for host, name, enc in con.execute(
            "select host_key,name,encrypted_value from cookies where host_key like '%mubu%'"
        ):
            if name != "Jwt-Token":
                continue
            v = bytes(enc)
            if v[:3] in (b"v10", b"v11"):
                v = unhost(AES.new(KEY, AES.MODE_CBC, IV).decrypt(v[3:]), host)
            else:
                v = v.lstrip(b"\x00").split(b"\x00", 1)[0]
            s = v.decode("utf-8", "ignore")
            if len(s) > 40:
                return s
    finally:
        shutil.rmtree(tmp.parent, ignore_errors=True)
    return None


def from_local_storage(profile):
    src = Path(profile, "Local Storage", "leveldb")
    tmp = Path(tempfile.mkdtemp())
    for f in src.iterdir():
        if f.is_file() and f.name not in ("LOCK",):
            try:
                shutil.copy(f, tmp / f.name)
            except OSError:
                pass
    found = {}
    try:
        db = plyvel.DB(str(tmp), create_if_missing=False)
        try:
            for k, v in db:
                try:
                    ks = k.decode("utf-8", "ignore")
                    vs = v.decode("utf-8", "ignore")
                except Exception:
                    continue
                if "Jwt-Token" in ks or "sessionToken" in ks:
                    found[ks.split("\x01")[-1]] = vs[1:] if vs[:1] in ("\x00", "\x01") else vs
        finally:
            db.close()
    except Exception as e:  # noqa: BLE001
        print(f"  [leveldb] {profile}: {e}", file=sys.stderr)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    return found


def main():
    token = None
    for profile in CANDIDATES:
        name = profile.replace(str(HOME / ".config") + "/", "")
        tok = from_cookies(profile)
        src = "cookie"
        if not tok:
            ls = from_local_storage(profile)
            for k, v in ls.items():
                if "Jwt-Token" in k and len(v) > 40:
                    tok, src = v, "localStorage"
            if not tok and ls:
                print(f"  [{name}] 有相关键但无可用 token: {list(ls)[:5]}")
        if tok:
            print(f"[命中] {name} / {src} / token {tok[:12]}…{tok[-6:]} (len={len(tok)})")
            token = tok
            break
        print(f"  [{name}] 未找到 Jwt-Token")

    if not token:
        sys.exit("没抓到 token —— 确认已在 Chrome 里登录 mubu.com 且标签页仍开着")

    tf = HOME / ".mubu_token"
    tf.write_text(json.dumps({
        "token": token,
        "user_id": None,
        "username": None,
        "member_id": None,
        "expires_at": int(time.time()) + 5400,
    }, indent=2))
    os.chmod(tf, 0o600)
    print(f"[写入] {tf} (600, 90 分钟有效期标记)")


if __name__ == "__main__":
    main()
