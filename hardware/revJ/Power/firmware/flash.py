"""KidsCamera P2.5: one foreground session per camera. No background service."""
from pathlib import Path
import hashlib,sys,time
from serial.tools.list_ports import comports
from pymcuprog.backend import Backend, SessionConfig
from pymcuprog.toolconnection import ToolSerialConnection
from intelhex import IntelHex

IMAGE=Path(__file__).with_name("power.hex")
EXPECTED="b2a08e5ba4b8be599ddf6592fe11547e61b5ce445f8ff9a361b21c8de0d64170"
def check(data):
    # 配布した試作版と同じHEXであることを確認。別ビルドは個別にレビューする。
    if hashlib.sha256(data).hexdigest()!=EXPECTED:
        raise ValueError("配布時とHEXが異なります。書き込みを中止しました。")
def ports():
    return {p.device:(p.vid,p.pid) for p in comports()}
def choose(before,now):
    # 待機開始前からあるCOMポートには触れない。
    new=set(now)-set(before)
    if not new:return None
    if len(new)!=1:raise ValueError("複数のポートを検出。カメラを1台だけ接続してください。")
    name=new.pop()
    if now[name]!=(0x10c4,0xea60):
        raise ValueError(f"{name} は対象のCP2102Nではありません。USB ID={now[name]}")
    return name
def program(api,path):
    ident=int.from_bytes(api.read_device_id(),"little")
    print(f"Device ID = {ident:06X}")
    if ident!=0x1E9227:
        raise ValueError("ATtiny402の署名と異なるため消去しません。")
    print("書き込み中です。USBを抜かないでください。",flush=True)
    api.erase()
    api.write_hex_to_target(str(path))
    if not api.verify_hex(str(path)):
        raise RuntimeError("書き込み後の読み戻しが一致しません。")
def main():
    check(IMAGE.read_bytes())
    if IntelHex(str(IMAGE)).segments()!=[(0,970)]:raise ValueError("HEXの範囲エラー")
    before=ports()
    print("カメラの電源OFF・電池2本取り外し・3V設定を確認。")
    print("待機中。対象のJ3に配線済みのCP2102NだけをPCに挿すと既存内容を消去して更新します。中止はCtrl+C。",flush=True)
    for _ in range(480):
        port=choose(before,ports())
        if port:
            time.sleep(1)
            if choose(before,ports())!=port:raise ValueError("ポートが変わりました。")
            break
        time.sleep(.25)
    else:raise TimeoutError("120秒経過。USBを抜き、ドライバーとケーブルを確認してください。")
    check(IMAGE.read_bytes())
    api=Backend()
    print("接続先",port,flush=True)
    api.connect_to_tool(ToolSerialConnection(serialport=port,baudrate=115200,timeout=2))
    try:
        cfg=SessionConfig("attiny402")
        cfg.interface="updi"
        api.start_session(cfg)
        try: program(api,IMAGE)
        finally: api.end_session()
    finally: api.disconnect_from_tool()
    print("PASS  読み戻し一致。USBとJ3の配線を外してから電池を戻してください。")
if __name__=="__main__":
    try:main()
    except (Exception,KeyboardInterrupt) as e:
        print("STOP  成功を確認できません。電池を入れず、原因を確認して再試行してください。",e)
        sys.exit(1)
