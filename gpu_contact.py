"""用本机 OpenCL 复算双战士战斗，逐轮留下可追踪的实验记录。"""
import argparse
from contextlib import ExitStack
import ctypes as c
from datetime import datetime,timezone
import hashlib
import json
from math import sqrt
import os
from pathlib import Path
from random import Random
import struct
from tempfile import TemporaryDirectory
from time import perf_counter
from types import TracebackType
from typing import Self,TextIO,TypedDict

import fast_contact as cpu
from client.contact_pack import MODEL,REPORT,verified
from contact_fit import Setup,arena

ROOT=Path(__file__).resolve().parent
MAX=65536


class Journal:
    def __init__(self,path: Path) -> None:
        self.path=path
        self.stream: TextIO

    def __enter__(self) -> Self:
        self.stream=self.path.open("x",encoding="utf8")
        self.start=perf_counter()
        self.record("start",time=datetime.now(timezone.utc).isoformat(),scope="warrior-first-casualty",
                    full_games=0,files={p:hashlib.sha256((ROOT/p).read_bytes()).hexdigest() for p in
                                        ("gpu_contact.py","contact.cl","fast_contact.py","fast_contact.cpp",
                                         "contact_fit.py","strike_fit.py","code_probe.py")})
        return self

    def record(self,event: str,**values: object) -> None:
        row=dict(event=event,seconds=round(perf_counter()-self.start,6),**values)
        print(json.dumps(row,ensure_ascii=False,allow_nan=False),file=self.stream,flush=True)

    def __exit__(self,kind: type[BaseException] | None,exc: BaseException | None,tb: TracebackType | None) -> None:
        try:
            if exc is None:
                self.record("finished")
            else:
                self.record("failed",reason=str(exc),error=type(exc).__name__)
        finally:
            self.stream.close()


def pack(cases: list[Setup]) -> bytes:
    if not 1<=len(cases)<=MAX:
        raise ValueError("invalid batch length")
    payload=bytearray()
    for s in cases:
        if len(s.hp)!=4 or len(s.rolls)!=4 or not -1<=s.absent<=3 or not all(1<=h<=100 for h in s.hp):
            raise ValueError("invalid setup")
        payload.extend(struct.pack("<9I",*s.hp,s.absent+1,*s.rolls))
    return bytes(payload)


def check(status: int) -> None:
    if status!=0:
        raise RuntimeError(f"OpenCL error {status}")


class Device:
    """仅选择 NVIDIA 4080 硬件。同步读回，计时包含执行和回传。"""
    def __init__(self,lookup: bytes) -> None:
        if len(lookup)!=1120000:
            raise ValueError("lookup size")
        for kill,loss,delta,valid,*hits in struct.iter_unpack("<28i",lookup):
            if (not 0<=kill<=1000 or not 0<=loss<=1000 or abs(delta)>10 or valid not in (0,1)
                    or min(hits)<1 or max(hits)>100):
                raise ValueError("invalid lookup values")
        self.lookup=lookup
        self.n=0
        self.stack=ExitStack()

    def __enter__(self) -> Self:
        with ExitStack() as cleanup:
            cleanup.callback(self.stack.close)
            self._prepare()
            cleanup.pop_all()
        return self

    def __exit__(self,kind: type[BaseException] | None,exc: BaseException | None,tb: TracebackType | None) -> None:
        self.stack.close()

    def _prepare(self) -> None:
        if os.name!="nt" or c.sizeof(c.c_void_p)!=8:
            raise RuntimeError("requires Windows x64")
        cl=self.cl=c.WinDLL(str(Path(os.environ["SystemRoot"])/"System32/OpenCL.dll"))
        ptr=c.c_void_p
        size=c.c_size_t
        count=c.c_uint()
        check(cl.clGetPlatformIDs(0,None,c.byref(count)))
        platforms=(ptr*count.value)()
        check(cl.clGetPlatformIDs(count,platforms,None))
        dev=ptr()
        for platform in platforms:
            status=cl.clGetDeviceIDs(ptr(platform),c.c_uint64(4),1,c.byref(dev),None)
            if status==-1:
                continue
            check(status)
            name=c.create_string_buffer(512)
            check(cl.clGetDeviceInfo(dev,0x102B,size(512),name,None))
            if b"NVIDIA GeForce RTX 4080" in name.value:
                self.name=name.value.decode("ascii")
                break
        else:
            raise RuntimeError("RTX 4080 unavailable")

        def create(kind: str,*args: object) -> c.c_void_p:
            call=getattr(cl,"clCreate"+kind)
            call.restype=ptr
            status=c.c_int()
            obj=ptr(call(*args,c.byref(status)))
            check(status.value)
            if not obj:
                raise RuntimeError("empty OpenCL handle")
            release={"ProgramWithSource":"Program","Buffer":"MemObject"}.get(kind,kind)
            self.stack.callback(getattr(cl,"clRelease"+release),obj)
            return obj

        context=create("Context",None,1,c.byref(dev),None,None)
        self.queue=create("CommandQueue",context,dev,c.c_uint64(0))
        src=c.c_char_p((ROOT/"contact.cl").read_bytes())
        program=create("ProgramWithSource",context,1,c.byref(src),None)
        if cl.clBuildProgram(program,1,c.byref(dev),b"-cl-std=CL1.2",None,None):
            message=c.create_string_buffer(32768)
            check(cl.clGetProgramBuildInfo(program,dev,0x1183,size(len(message)),message,None))
            raise RuntimeError(message.value.decode(errors="replace")[:3000])
        self.kernel=create("Kernel",program,b"contact")
        self.mem: list[c.c_void_p]=[]
        for i,length in enumerate((len(self.lookup),36*MAX,80,40*MAX)):
            buf=create("Buffer",context,c.c_uint64(2 if i==3 else 4),size(length),None)
            self.mem.append(buf)
            check(cl.clSetKernelArg(self.kernel,i,size(c.sizeof(ptr)),c.byref(buf)))
        self._write(0,self.lookup)

    def _write(self,index: int,raw: bytes) -> None:
        check(self.cl.clEnqueueWriteBuffer(self.queue,self.mem[index],1,c.c_size_t(0),c.c_size_t(len(raw)),
                                          c.c_char_p(raw),0,None,None))

    def upload(self,raw: bytes) -> None:
        if not 0<len(raw)<=36*MAX or len(raw)%36:
            raise ValueError("input size")
        for a,b,h,d,absent in struct.iter_unpack("<5I16x",raw):
            if min(a,b,h,d)<1 or max(a,b,h,d)>100 or absent>4:
                raise ValueError("invalid arena")
        self._write(1,raw)
        self.n=len(raw)//36

    def traces(self,first: list[int],second: list[int]) -> bytes:
        for w in (first,second):
            if not self.n or len(w)!=10 or any(type(x) is not int or abs(x)>2048 for x in w):
                raise ValueError("invalid input or policy")
        self._write(2,struct.pack("<20i",*first,*second))
        size=c.c_size_t
        count=size(2*self.n)
        check(self.cl.clEnqueueNDRangeKernel(self.queue,self.kernel,1,None,c.byref(count),None,0,None,None))
        result=c.create_string_buffer(40*self.n)
        check(self.cl.clEnqueueReadBuffer(self.queue,self.mem[3],1,size(0),size(len(result)),result,0,None,None))
        return result.raw


class Result(TypedDict):
    weights: list[int]
    epochs: int
    batch: int
    history: list[dict[str,object]]
    local_bouts: int
    games: int


def train(device: Device,log: Journal,epochs: int,batch: int,*,initial: list[int] | None=None) -> Result:
    """每轮复用同一批初选样本。复赛使用下一段独立样本。"""
    if not 1<=epochs<=64 or not 4<=batch<=MAX//3 or batch%4:
        raise ValueError("bad training split")
    baseline=initial is None
    parent=[0]*10 if baseline else list(initial)
    phase="baseline" if baseline else "challenge"
    seed=932117 if baseline else 932118
    rng=Random(seed)
    history: list[dict[str,object]]=[]
    count=0
    log.record("training",phase=phase,initial=parent,seed=seed,epochs=epochs,batch=batch)

    def upload(start: int,size: int) -> None:
        device.upload(pack([arena(n) for n in range(start,start+size)]))

    def margin(child: list[int]) -> int:
        nonlocal count
        buf=device.traces(child,parent)
        count+=len(buf)//20
        return sum(a-b for a,b in struct.iter_unpack("<16xI16xI",buf))

    for epoch in range(epochs):
        begin=perf_counter()
        start=(2100000 if baseline else 120000000)+4*epoch*batch
        upload(start,batch)
        scale=24 if epoch<epochs//2 else 8
        choices: list[list[int]]=[]
        for _ in range(3 if baseline else 12):
            shift=[rng.randint(-scale,scale) for _ in range(10)]
            choices.extend([[w+s*x for w,x in zip(parent,shift,strict=True)] for s in (-1,1)])
        margins=[margin(c) for c in choices]
        best=margins.index(max(margins))
        confirm=0
        if margins[best]>0:
            upload(start+batch,3*batch)
            confirm=margin(choices[best])
            if confirm>0:
                parent=choices[best]
        row=dict(start=start,margins=margins,selected=best,rematch=confirm)
        history.append(row)
        log.record("epoch",phase=phase,number=epoch+1,**row,challenger=choices[best],weights=parent,
                   accepted=confirm>0,retested=margins[best]>0,bouts=count,elapsed_s=perf_counter()-begin)
    return Result(weights=parent,epochs=epochs,batch=batch,history=history,local_bouts=count,games=0)


def score(buf: bytes) -> dict[str,float]:
    """每组两次换边合成一个样本，平局计半分。"""
    if len(buf)<80 or len(buf)%40:
        raise ValueError("incomplete pairs")
    wins=ties=losses=total=squares=0
    for a,b in struct.iter_unpack("<16xI16xI",buf):
        if max(a,b)>2:
            raise ValueError("invalid result")
        wins+=(a==2)+(b==0)
        ties+=(a==1)+(b==1)
        losses+=(a==0)+(b==2)
        total+=a-b
        squares+=(a-b)**2
    n=len(buf)//40
    half=1.96*sqrt((squares-total**2/n)/(n*(n-1)))/4
    return dict(pairs=n,wins=wins,ties=ties,losses=losses,score=0.5+total/(4*n),half95=half)


def run(game: Path,log: Journal) -> None:
    weights=verified(game,MODEL,REPORT)
    base=json.loads(MODEL.read_bytes())
    with TemporaryDirectory() as tmp:
        exe=cpu.compile_kernel(Path(tmp))
        start=perf_counter()
        lookup=cpu.tables()
        ready=perf_counter()
        with Device(lookup) as dev:
            log.record("ready",device=dev.name,table_s=ready-start,device_s=perf_counter()-ready,
                       model_sha256=hashlib.sha256(MODEL.read_bytes()).hexdigest(),
                       lookup_sha256=hashlib.sha256(lookup).hexdigest())
            begin=perf_counter()
            native=cpu.train(exe,lookup,32,160)
            mid=perf_counter()
            replay=train(dev,log,32,160)
            end=perf_counter()
            if native!=replay or any(v!=base[k] for k,v in replay.items()) or replay["weights"]!=weights:
                raise ValueError("baseline mismatch")
            log.record("matched",cpu_s=mid-begin,gpu_with_log_s=end-mid,bouts=replay["local_bouts"])

            def compare(first: list[int],second: list[int],seed: int) -> None:
                begin=perf_counter()
                cases=[arena(i) for i in range(seed,seed+MAX)]
                generated=perf_counter()
                dev.upload(pack(cases))
                uploaded=perf_counter()
                data=dev.traces(first,second)
                complete=perf_counter()
                expected,inner=cpu.evaluate(exe,lookup,cases,first,second)
                done=perf_counter()
                if data!=expected:
                    raise ValueError("trace mismatch")
                log.record("comparison",seed=seed,first=first,second=second,generate_s=generated-begin,
                           gpu_pack_upload_s=uploaded-generated,gpu_call_read_s=complete-uploaded,
                           cpu_pack_call_s=done-complete,cpu_kernel_s=inner,
                           sha256=hashlib.sha256(data).hexdigest(),**score(data))

            compare(weights,[0]*10,94000000)
            begin=perf_counter()
            trial=train(dev,log,16,4096,initial=weights)
            log.record("candidate",elapsed_s=perf_counter()-begin,bouts=trial["local_bouts"],weights=trial["weights"])
            compare(trial["weights"],weights,130000000)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("game",type=Path)
    parser.add_argument("journal",type=Path)
    args=parser.parse_args()
    with Journal(args.journal) as journal:
        run(args.game,journal)
    print(args.journal)
