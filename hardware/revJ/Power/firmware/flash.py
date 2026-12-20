"""P2.5 のオフライン照合専用。実機用ドライバーは使用しない。"""
import hashlib
from pathlib import Path


if __name__ == "__main__":
    raise SystemExit(
        "停止: P2.5 への適合は未確認です。実機接続・消去・書き込みは無効です。"
        " 機器を接続せず CHECKS.md の test_flash.py を参照してください。"
    )


IMAGE=Path(__file__).with_name("power.hex")
EXPECTED="b2a08e5ba4b8be599ddf6592fe11547e61b5ce445f8ff9a361b21c8de0d64170"
def check(data):
    # 配布した試作版と同じHEXであることを確認。別ビルドは個別にレビューする。
    if hashlib.sha256(data).hexdigest()!=EXPECTED:
        raise ValueError("配布時とHEXが異なります。照合に失敗しました。")


def choose(before,now):
    # 待機開始前からあるCOMポートには触れない。
    new=set(now)-set(before)
    if not new:return None
    if len(new)!=1:raise ValueError("複数のポートを検出。対象を特定できません。")
    name=new.pop()
    if now[name]!=(0x10c4,0xea60):
        raise ValueError(f"{name} は対象のCP2102Nではありません。USB ID={now[name]}")
    return name
