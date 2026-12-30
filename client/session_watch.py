"""独立观察已启动的双席试验。只报告退出原因，不写游戏文件。"""
import argparse
from dataclasses import dataclass
import hashlib
from pathlib import Path
import re
from time import monotonic,sleep


@dataclass
class Watch:
    session: str
    start: float
    last: float
    number: int=0
    reason: str=""
    end_seen: bool=False

    def feed(self,line: str,now: float) -> None:
        if line=="EndGameMenu: Showing EndGame Menu":
            self.end_seen=True
        if not line.startswith("PairTrial: PAIR5|"):
            return
        fields=line.split("|")
        if len(fields)<5 or not fields[1].isdecimal() or self.reason:
            raise ValueError("invalid event or mixed session")
        if self.number==0 and fields[1:]!=["1","1","0","session",self.session,"841729","381629","150","0"]:
            raise ValueError("wrong experiment")
        if int(fields[1])!=self.number+1 or (self.number and fields[4]=="session"):
            raise ValueError("unexpected event order")
        self.number+=1
        self.last=now
        if fields[4] in {"refuse","cutoff","terminal"}:
            self.reason=fields[4]

    def stop(self,now: float) -> str:
        if self.reason=="terminal" and not self.end_seen and now-self.last<25:
            return ""
        if self.reason:
            return self.reason
        if self.number and now-self.last>=90:
            return "stalled"
        if not self.number and now-self.start>=360:
            return "no_session"
        if now-self.start>=2100:
            return "deadline"
        return ""


def observe(log: Path,controller: Path,pid: int,started: float) -> None:
    """读取新写入的日志。忽略启动前的旧局和还没换行的尾部。"""
    import ctypes
    kernel=ctypes.WinDLL("kernel32",use_last_error=True)
    kernel.OpenProcess.restype=ctypes.c_void_p
    proc=ctypes.c_void_p(kernel.OpenProcess(0x100000,False,pid))
    if not proc:
        raise OSError(ctypes.get_last_error(),"cannot watch process")
    try:
        raw=controller.read_bytes()
        match=re.fullmatch(rb'local longTrial="([0-9a-f]{64})"',raw.splitlines()[0])
        if not match:
            raise ValueError("missing session")
        start=monotonic()
        watch=Watch(match[1].decode(),start,start)
        print("watching",pid,hashlib.sha256(raw).hexdigest(),flush=True)
        offset=0
        while True:
            status=kernel.WaitForSingleObject(proc,0)
            if status==0:
                print("exited",flush=True)
                return
            if status!=258:
                raise OSError(ctypes.get_last_error(),"invalid process handle")
            now=monotonic()
            if log.is_file() and log.stat().st_mtime>=started:
                with log.open("rb") as stream:
                    stream.seek(offset)
                    for line in stream:
                        if not line.endswith(b"\n"):
                            break
                        watch.feed(line.decode("utf8",errors="replace").rstrip("\r\n"),now)
                        offset+=len(line)
            reason=watch.stop(now)
            if reason:
                print(reason,watch.number,flush=True)
                return
            sleep(2)
    finally:
        kernel.CloseHandle(proc)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("log",type=Path)
    parser.add_argument("controller",type=Path)
    parser.add_argument("pid",type=int)
    parser.add_argument("started",type=float)
    args=parser.parse_args()
    observe(args.log,args.controller,args.pid,args.started)
