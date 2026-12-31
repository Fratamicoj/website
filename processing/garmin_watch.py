"""Read GPS activities from one USB Garmin. Never modify device storage."""
from __future__ import annotations

import ctypes as C
from contextlib import contextmanager
import hashlib
from pathlib import Path
import re
import struct
from .tracks import read_fit, MAX

VENDOR = 0x091e
# Only session control, device info, storage listing, object metadata and reads.
OPEN, CLOSE, STORES, HANDLES, INFO, READ = 0x1002, 0x1003, 0x1004, 0x1007, 0x1008, 0x1009


class WatchError(Exception):
    pass


def endpoints(raw):
    """Find a single MTP/PTP interface and its bulk pipes without changing USB mode."""
    pos = 0
    interfaces = []
    current = None
    while pos + 2 <= len(raw):
        size, kind = raw[pos:pos+2]
        if size < 2 or pos + size > len(raw):
            raise WatchError("Invalid USB configuration.")
        desc = raw[pos:pos+size]
        if kind == 4 and size >= 9:
            current = None
            if desc[3] == 0 and desc[5] in (6, 255) and desc[4] >= 3:
                current = {"index":desc[2]}
                interfaces.append(current)
        if kind == 5 and current is not None and size >= 7 and desc[3] & 3 == 2:
            current["in" if desc[2] & 128 else "out"] = desc[2]
        pos += size
    pairs = [x for x in interfaces if "in" in x and "out" in x]
    if len(pairs) != 1:
        raise WatchError("Select MTP or File Transfer on the watch, then reconnect it.")
    return pairs[0]


@contextmanager
def open_usb():
    path = next((p for p in (Path("/opt/homebrew/opt/libusb/lib/libusb-1.0.dylib"),
                              Path("/usr/local/opt/libusb/lib/libusb-1.0.dylib")) if p.exists()), None)
    if not path:
        raise WatchError("This Mac needs libusb. Install it with brew install libusb.")
    u = C.CDLL(str(path))
    u.libusb_error_name.restype = C.c_char_p
    def check(code):
        if code < 0:
            message = u.libusb_error_name(code).decode()
            raise WatchError(f"USB error ({message}). Close Garmin Express or other transfer apps and reconnect.")
        return code
    context = C.c_void_p()
    handle = C.c_void_p()
    devices = C.POINTER(C.c_void_p)()
    claimed = None
    check(u.libusb_init(C.byref(context)))
    try:
        count = check(u.libusb_get_device_list(context, C.byref(devices)))
        matches = []
        for i in range(count):
            device = C.c_void_p(devices[i])
            desc = C.create_string_buffer(18)
            if u.libusb_get_device_descriptor(device,desc) == 0:
                vendor, product = struct.unpack_from("<HH",desc.raw,8)
                if vendor == VENDOR:
                    matches.append((device,product))
        if not matches:
            raise WatchError("No Garmin accessible over USB. Reconnect it, select MTP, and allow the accessory on the Mac.")
        if len(matches) > 1:
            raise WatchError("Connect only one Garmin for this import.")
        device, product = matches[0]
        if product == 3:
            raise WatchError("The watch is in Garmin mode. Select MTP on the watch and reconnect.")
        check(u.libusb_open(device,C.byref(handle)))
        buf = C.create_string_buffer(4096)
        # Standard USB GET_DESCRIPTOR for the active device's first configuration.
        size = check(u.libusb_control_transfer(handle,0x80,6,0x0200,0,buf,len(buf),5000))
        pipes = endpoints(buf.raw[:size])
        check(u.libusb_claim_interface(handle,pipes["index"]))
        claimed = pipes["index"]
        def transfer(data=None):
            dest = C.create_string_buffer(65536) if data is None else C.create_string_buffer(data,len(data))
            used = C.c_int()
            pipe = pipes["in" if data is None else "out"]
            check(u.libusb_bulk_transfer(handle,pipe,dest,len(dest),C.byref(used),15000))
            if data is not None and used.value != len(data):
                raise WatchError("Interrupted USB request.")
            return dest.raw[:used.value]
        yield transfer
    finally:
        if claimed is not None:
            u.libusb_release_interface(handle,claimed)
        if handle:
            u.libusb_close(handle)
        if devices:
            u.libusb_free_device_list(devices,1)
        u.libusb_exit(context)


def ids(data):
    if len(data) < 4 or len(data) > 400004:
        raise WatchError("Invalid MTP listing.")
    n, = struct.unpack_from("<I",data)
    if len(data) != (n+1)*4:
        raise WatchError("Truncated MTP listing.")
    return struct.unpack_from(f"<{n}I",data,4)


def string(data, start):
    if start >= len(data):
        return "",start
    end = start+1+2*data[start]
    if end > len(data):
        raise WatchError("Truncated MTP object name.")
    return data[start+1:end].decode("utf-16le",errors="replace").rstrip("\0"),end


class Reader:
    def __init__(self, transfer):
        self.transfer = transfer
        self.transaction = 0
        self.buffer = bytearray()

    def _fill(self, length):
        if length > MAX+12:
            raise WatchError("Activity exceeds the transfer limit.")
        empty = 0
        while len(self.buffer) < length:
            chunk = self.transfer()
            if not chunk:
                empty += 1
                if empty > 3:
                    raise WatchError("Empty USB response.")
            self.buffer.extend(chunk)

    def request(self, op, *args):
        if op not in (OPEN, CLOSE, STORES, HANDLES, INFO, READ):
            raise ValueError("Unsupported MTP operation")
        tx = self.transaction
        self.transaction += 1
        self.transfer(struct.pack("<IHHI"+"I"*len(args),12+4*len(args),1,op,tx,*args))
        result = b""
        for _ in range(2):
            self._fill(12)
            size,kind,code,response = struct.unpack_from("<IHHI",self.buffer)
            if size < 12 or response != tx:
                raise WatchError("Unexpected MTP response. Reconnect the watch.")
            self._fill(size)
            payload = bytes(self.buffer[12:size])
            del self.buffer[:size]
            if kind == 3 and code == 0x2001:
                return result
            if kind != 2 or code != op:
                raise WatchError(f"Watch declined read request {op:04x} with response {code:04x}. Reconnect in MTP mode.")
            result = payload
        raise WatchError("Missing MTP response.")

    def children(self, storage, parent):
        for handle in ids(self.request(HANDLES,storage,0,parent)):
            data = self.request(INFO,handle)
            if len(data) < 53:
                continue
            format_id, _, size = struct.unpack_from("<HHI",data,4)
            name, offset = string(data,52)
            created, offset = string(data,offset)
            modified, _ = string(data,offset)
            yield handle, name, format_id == 0x3001, size, created or modified

    def activities(self):
        items = []
        for storage in ids(self.request(STORES)):
            folders = [0xffffffff]
            for part in ("garmin","activity"):
                folders = [h for parent in folders for h,name,folder,_,_ in self.children(storage,parent)
                           if folder and name.casefold() == part]
            for parent in folders:
                for handle,name,folder,size,date in self.children(storage,parent):
                    if not folder and name.lower().endswith(".fit") and size <= MAX:
                        items.append((date,name,size,handle))
        for _,name,size,handle in sorted(items,reverse=True):
            data = self.request(READ,handle)
            if size and size != len(data):
                raise WatchError("Incomplete FIT transfer. Reconnect and retry.")
            yield name,data


def mounted_folders():
    volumes = Path("/Volumes")
    if not volumes.exists():
        return []
    return [p for p in volumes.glob("*/[Gg][Aa][Rr][Mm][Ii][Nn]/[Aa][Cc][Tt][Ii][Vv][Ii][Tt][Yy]")
            if p.is_dir() and not p.is_symlink() and not p.parents[1].is_symlink()]


@contextmanager
def recordings():
    folders = mounted_folders()
    if len(folders)>1:
        raise WatchError("More than one Garmin volume. Connect just one device.")
    if folders:
        paths = [p for p in folders[0].iterdir() if p.suffix.lower()==".fit" and
                 p.is_file() and not p.is_symlink() and not p.name.startswith(".") and p.stat().st_size <= MAX]
        yield ((p.name,p.read_bytes()) for p in sorted(paths,key=lambda p:p.stat().st_mtime,reverse=True))
        return
    with open_usb() as transfer:
        watch = Reader(transfer)
        watch.request(OPEN,1)
        try:
            yield watch.activities()
        finally:
            try:
                watch.request(CLOSE)
            except WatchError:
                pass


def copy_gps(root, source, limit):
    """Keep full originals, skipping indoor activities and malformed files."""
    seen = set()
    scanned = skipped = 0
    for name,data in source:
        scanned += 1
        try:
            _,_,legs = read_fit(data)
            points = legs[0]
            if not points or not all(abs(p[0])<=90 and abs(p[1])<=180 for p in points):
                continue
            if not any(p[:2]!=points[0][:2] for p in points[1:]):
                continue
        except (ValueError, IndexError):
            skipped += 1
            continue
        key = hashlib.sha256(data).hexdigest()
        if key in seen:
            continue
        safe_name = re.sub(r"[^A-Za-z0-9._ -]","_",name).lstrip(". ")[:175]
        if not safe_name.lower().endswith(".fit"):
            safe_name = "activity.fit"
        folder = root/"Tracks"/"Watch"/key[:16]
        folder.mkdir(parents=True,exist_ok=True)
        path = folder/safe_name
        if path.exists():
            if hashlib.sha256(path.read_bytes()).hexdigest() != key:
                raise WatchError("A local copy differs from its original. Kept both locations untouched.")
        else:
            from strava_sync import write
            write(path,data)
        seen.add(key)
        if len(seen)==1 or len(seen)%10==0:
            print(f"{len(seen)} verified GPS recordings on disk.",flush=True)
        if len(seen) >= limit:
            break
    print(f"Checked {scanned} FIT files. {len(seen)} distinct GPS recordings. {skipped} unreadable files.")
    return len(seen)


def import_watch(root,limit=100):
    print("Reading the connected Garmin's Activity folder. Leave the watch connected.",flush=True)
    with recordings() as files:
        return copy_gps(root,files,limit)
