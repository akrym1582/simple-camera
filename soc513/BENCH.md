# 共通の PC 試験と旧 SOC5.13 開発用イメージの範囲

[PC からの手順](README.md) ｜ [M516](../hardware/soc516/README.md) ｜ 旧 [端子と給電の審査](../hardware/soc513/README.md)

**実カードに書かないでください。** ここで扱う2つの SD_CARD イメージは同じ Mini A のブート構成を持ちます。どちらも実機起動、電池動作、撮影、USB 直結を許可するものではありません。

| プロファイル | PID 1 の設計 | 対象 |
|---|---|---|
| `inspection`（引数なしでも選択） | [待機のみ](image/init.c) | 従来の構成検査。撮影アプリを自動起動しない |
| `bench` | [開発用 init](image/bench-init.c) から ARM 版 camera を起動 | RAM 内で撮影処理を自己検査し、合格後に監督用の入力を待つ |

## 初めに PC で画面とボタンを試す

[ガイドのステップ2](README.md) と同じシェルで続けます。次は電源ボタンを離す、シャッターを押して離す、確認終了、2秒長押しの順です。

```sh
mkdir "$trial/session"
printf '0 1 0\n10 0 0\n50 1 0\n100 0 0\n1200 0 0\n1250 1 0\n3250 1 0\n' |
  build/camera run "$trial/session" "$trial/input.nv12" > "$trial/lcd.raw"
python3 - "$trial" <<'PY'
import sys
from pathlib import Path
from PIL import Image
root = Path(sys.argv[1])
data = (root/"lcd.raw").read_bytes()
size = 320*240*2
assert len(data)==size*3
for i in range(3):
    frame=data[i*size:(i+1)*size]
    rgb=bytearray()
    for j in range(0,size,2):
        v=int.from_bytes(frame[j:j+2],"big")
        rgb.extend(((v>>11)*255//31, ((v>>5)&63)*255//63, (v&31)*255//31))
    Image.frombytes("RGB",(320,240),bytes(rgb)).save(root/f"screen{i}.png")
with Image.open(root/"session/IMG00000001.JPG") as image:
    image.load()
    assert image.size==(2304,1296)
print(root)
PY
```

出力先の screen0.png、screen1.png、screen2.png が順に構図、保存確認、構図です。確認だけ下端に白線があります。RGB565 は上位バイトから並び、上下30行の余白を取ります。確認は保存したフレームから作る縮小表示です。[過去写真の閲覧と専用の LCD 試験経路](PANEL.md) は別項を参照してください。

- [操作](controls.h) の各行は単調時刻 ms、ボタンのビット（上面1、モード2、前4、次8、解放0）、USB 検出 1／なし 0。起動押下を離すまで無視。30 ms 未満は捨て、2,000 ms 未満の短押しは離したときだけ新規取得。長押しは押し続けている間にも時刻入力が必要です。受付を終了しディレクトリを同期します。保持解除や OS 電源断はしません。
- [セッション](session.h) は解放中に入力があれば最短250 ms 間隔で表示を更新します。これはフレームレート保証ではありません。同期保存が成功した場合だけ約1秒確認表示。USB 検出、時刻逆行は受付停止。撮影中に別スレッドで USB を監視する機能はありません。イベント送信側は処理済みの応答を待ち、古い押下をためない設計が必要です。物理チャタリングと長時間の保存中断は実機待ちです。

## BENCH-RAM の起動経路と書き出しの分離

開発像は新しい4 MiB の tmpfs を確認し、灰色の模擬フレームと固定入力を使い `camera ram-check` を起動します。子の終了・JPEG の存在・表示3枚の長さを確認。結果は RAM の /run/passed または /run/failed。これは想定動作です。QEMU で実行した範囲はアプリ単体であり、カーネル、PID 1 のマウント・起動や実センサーではありません。

自己検査後は root 専用 FIFO（/run/control と /run/output）で監督側を待ちます。1バイト目でモードを固定し、子の終了後に別モードで再起動しません。カードの識別・健全性確認とマウントを行う監督側、ボタン読取、SPI、USB gadget はこの像には含めていません。**そのままでは実機撮影も PC からの取り出しも開始できません。**

| 入力 | 必須条件 | 処理 |
|---|---|---|
| C | /userdata/DCIM が mmcblk1p5 と一致する書込可能な ext4 | `camera run` の auto 入力で実センサーを選び、操作行から撮影・表示 |
| R | 同じ領域を読み取り専用で用意 | `camera transfer` の ro 入力。カメラを開かず、接続全体で排他 |

監督側は入力 FIFO を開き、出力を読み取れる状態にしてからモードを送る必要があります。撮影側と転送側で同一ディレクトリのロックを共有。転送は READY 行の後、確定名 IMG＋数字8桁＋.JPG と改行に対して、バイト数行と指定サイズの原本だけを返します。切断後の部分コピーを原本とみなさないこと。これはローカルのプロセス間インターフェースです。USB 接続用の規格ではありません。ブロックデバイスを PC に公開せず、Linux と PC の同時書込みは行いません。

実装前にカードの UUID と容量、ジャーナル回復が必要な場合の安定給電、電圧・突入・ESD、起動時の USB_NDET と HOLD、保存中の給電切替を確認します。現在の基板では USB を挿すだけで電池の電源経路が切れ、ソフトで保存完了まで待てる保証がありません。USB に挿して動作確認しないこと。

## ISP 出力の確認と校正

固定 SDK の [Mini 接続定義](https://github.com/LuckfoxTECH/luckfox-pico/blob/824b817f889c2cbff1d48fcdb18ab494a68f69d1/sysdrv/source/kernel/arch/arm/boot/dts/rv1103-luckfox-pico-ipc.dtsi#L119-L309) と [出力ドライバー](https://github.com/LuckfoxTECH/luckfox-pico/blob/824b817f889c2cbff1d48fcdb18ab494a68f69d1/sysdrv/source/kernel/drivers/media/platform/rockchip/isp/capture.c#L745-L818) を参照。

1. [追加検査](image/check_media.py) は SD 像内の既定 FIT の DTB と IQ を再抽出。SC3336→2レーン D-PHY→MIPI CSI2→CIF、SDITF→ISP の相互参照、CIF の対応、normal/day の AE・WB 設定、BT.601 full、LDCH 無効を確認します。
2. [機器の選択](graph.c) は AIQ が返したセンサーの ACTIVE 2304×1296 SBGGR10 と、rkcif-mipi-lvds → rkisp-isp-subdev → rkisp_mainpath の有効な接続を要求します。メジャー・マイナー番号でノードを解決し、[SDK の手法](https://github.com/LuckfoxTECH/luckfox-pico/blob/824b817f889c2cbff1d48fcdb18ab494a68f69d1/project/app/rk_smart_door/smart_door/common/rkaiq_3A/rkaiq_3A_server.c#L172-L191)で AIQ の出力とセンサー名を突合。既定のリンクを勝手に張り替えません。名前や接続が違うと停止します。
3. [取得](sensor.c) は NV12 を S_FMT で要求し G_FMT で再確認。1平面、プログレッシブ、JPEG 色空間、601 full、偶数ストライド2304〜4096、サイズを照合して余白を除去します。AIQ の色空間応答も照合します。実機での形式・色・IQ 適合、全経路の ACTIVE 値は未確認。毎回 AIQ を初期化するため連続プレビューの性能は未達です。
4. IQ 内の無効な LDCH に別センサー名のメッシュ参照があります。流用しません。実機で検証した個体の格子 CSV だけを `CALIBRATION_CSV` 環境変数に絶対パスで指定して `bash image/build.sh bench` を実行すると、fit.py の推定係数を init に組み込み、C の撮影と表示に渡します。適用値は manifest.txt の lens_k で確認します。CSV や写真は収録しません。既定値は0。センサー交換時は再校正が必要です。

## 配布の確認状況

固定 SDK の sysdrv/source/uboot/rkbin/LICENSE は同梱物の再配布を条件付きで認めています。AIQ API ヘッダーには Apache-2.0 表記がありますが、同じ許諾が release_camera_engine_rkaiq_rv1106 の共有ライブラリと IQ、別ディレクトリの JPEG バイナリに及ぶ根拠は確認できませんでした。Linux・U-Boot 等の対応ソースと告知も別に必要です。所有者限定でも第三者バイナリを渡せると判断せず、Git と CI には生成物を置きません。検証票と手元での生成手順を共有します。
