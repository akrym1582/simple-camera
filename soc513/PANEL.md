# Mini A と M516・旧 M513 の操作系を検証する開発版

[SOC5.17 の配置](../hardware/soc517/README.md) ｜ [M516 の組立と電源](../hardware/soc516/README.md) ｜ [PC で試す](BENCH.md) ｜ [Linux の準備](README.md) ｜ 旧 [組立・電源・光学の確認](../hardware/soc513/README.md)

**PANEL-LAB は技術者のレビュー用です。発注・通電・書込み・PC 直結・子どもの使用は保留です。** 初心者は PC の模擬試験までにしてください。実機用のコードは入っていますが、既定の生成像は撮影開始を許可しません。SPI0 のドライバーはこのプロファイルだけ起動時にピンを確保するので、ピンが常に無電圧とも限りません。

## PC で既存 JPEG を見る

[BENCH の画面例](BENCH.md)の直後に同じシェルで実行します。模擬入力のビットは上面1、モード2、前4、次8。0 は全解放です。最後の列は USB 検出です。

```sh
printf '0 0 0\n50 2 0\n100 0 0\n150 4 0\n200 0 0\n250 8 0\n300 0 0\n350 2 0\n400 0 1\n' |
  build/camera run "$trial/DCIM" "$trial/input.nv12" > "$trial/gallery.raw"
python3 - "$trial/gallery.raw" <<'PY'
from pathlib import Path
import sys
b=Path(sys.argv[1]).read_bytes()
n=320*240*2
assert len(b)==n*5
assert b[n:2*n]==b[3*n:4*n] and b[n:2*n]!=b[2*n:3*n]
assert b[:n]==b[4*n:]
print("preview / newest / previous / newest / preview OK")
PY
```

モードで最新番号を開き、前・次は端で折り返します。上面短押しでも構図へ戻り、この操作では撮影しません。[再生処理](gallery.h) はこのカメラの逐次 JPEG だけを対象に、番号を走査し、1枚を1/8で復号します。空なら黒、破損・対象外なら赤帯。既存写真は削除しません。

## 端子を重複させない

[Waveshare 17344](https://www.waveshare.com/2inch-lcd-module.htm) は [2inch LCD Module](https://www.waveshare.com/wiki/2inch_LCD_Module) の ST7789V。メーカーの [サンプル](https://files.waveshare.com/upload/8/8d/LCD_Module_RPI_code.zip) の RaspberryPi/python/lib/LCD_2inch.py で横向きの MADCTL 0x70 と RGB565 0x05 を照合しました。参照時の ZIP SHA256 は `07afa6be35a710a7e811435eb048e474988cee0946e8e6e99a11b59f0644f0ac`。再配布はしていません。パネル電圧やガンマの個別調整は未導入。表示方向、色、初期化時間、最高転送速度、BL の駆動電流と極性は実物で要確認です。

| M516・旧 M513 | Mini A | 実装 |
|---|---|---|
| J3.6〜8 → J2.5/4/3 | GPIO1_C0/C1/C2 | SPI0 M0 ハード CS0、CLK、MOSI。モード0、8ビット、上限4 MHzを試験値に設定。CS は GPIO から操作しない |
| J3.9〜11 → J2.8/6/7 | GPIO1_C3/C4/C5 | BL、DC、RST。消灯で初期化し最初の送信後に点灯。J2.1 は V33、2 は GND |
| J3.12〜14 | GPIO1_D0/D1/D2 | モード、前、次。内部プルアップを要求し Low で押下 |
| J3.15 | GPIO1_D3 | 上面。J4 接点で PRESS が Low になり Q4 がオフ、KEY のプルアップによる High を押下と解釈する回路上の予想。低電圧時も要確認 |
| J3.18 | GPIO0_A4 | USB_NDET。プルアップ入力、Low または読取失敗で撮影不可。HOLD と LED は操作しない |

[SDK の汎用定義](https://github.com/LuckfoxTECH/luckfox-pico/blob/824b817f889c2cbff1d48fcdb18ab494a68f69d1/sysdrv/source/kernel/arch/arm/boot/dts/rv1103-luckfox-pico-ipc.dtsi#L314-L335) は MISO が BL と競合、fbtft の BL が USB_NDET と競合します。[専用差分](image/panel.dtsi) で MISO と fbtft を除外し、CS0 は spidev だけに割り当てます。[入出力](panel.c) はラベル gpio0/1 でバンクを選び、プルアップ・SPI 設定が失敗したら停止。10 ms ごとに3回一致で確定します。同期撮影・描画の間はポーリングできず、短い押下の取りこぼしや USB 挿入時の即時停止は保証できません。

## マウントと終了

[生成方法](README.md)の `bash image/build.sh panel517` が SOC5.17 用です。同じ M516 の旧ケースには `panel516` を使います。旧 M513 のみ `panel` を使います。実行先は PC の空の出力先に限ります。別の像の区画を組み合わせないでください。

- [PID 1](image/bench-init.c) の RAM 自己検査後に [監督処理](image/media.h) を実行。技術者が独立の安定給電と配線を承認し、起動時に個体の写真領域 UUID と一致する明示指定を与えた場合だけ撮影側に分岐する設計です。生成時の環境と選択 DTB にその指定がないことを検査します。UUID は取り違え検知用で認証ではありません。ブートローダーからの指定方法、保持回路と実際の起動は未検証です。
- 既定は root 専用 FIFO で待機。監督側から R の入力があれば読取専用・noload で起動し、プロセス間のファイル読出しのみ許可します。送信側は同梱しません。USB gadget は無効。将来は MTP の読取限定を候補とし、削除・アップロード・同時書込みは許可しません。USB 電流・電圧、抜き差し、適法な識別子、PC 互換性が未確認で、現版を PC に接続しても転送できません。
- 固定 SD_CARD レイアウトのルート p6 と同じカードの p5 を前提に、容量256 MiB、ラベル、UUID、ext4 の状態とジャーナル回復不要を[検査](image/storage.h)。不一致ならマウントせず停止。自動修復・初期化なし。異常終了後に復旧が必要なカードは別途保護して検査します。
- 上面2秒長押しで受付終了。処理中の保存後、ディレクトリ同期、消灯・デバイス解放、子プロセス終了、書込側の syncfs、通常アンマウントの順。失敗なら成功印を付けません。強制解除や OS 停止、HOLD 解除、給電切替は行いません。ハードが先に電池経路を切る場合には間に合いません。

## 旧 M513 の検証範囲

[検査ハッシュ](evidence/panel/SHA256SUMS) ｜ [収録一覧](evidence/panel/manifest.txt)。Ubuntu 24.04 の新規出力で SDK・カーネルとアプリを工程別にビルド。旧検査の SPI 全面禁止を専用構成だけ正しい3パッドと単一 CS0 の検査に修正し再梱包しました。実像のスーパーブロックを抽出して正しい UUID の受入と異なる UUID の拒否を確認。QEMU では展開したアプリの11件合格、ホスト専用2件除外です。実 GPIO、SPI、マウント、PID 1、操作遅延、画質、安全性は未確認です。
