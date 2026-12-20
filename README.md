# KidsCamera

**experimental** — Raspberry Pi Zero 2 W と標準可視光版 Camera Module 3 で JPEG を 1 枚撮るための試作です。起動・撮影・電源断は実機未試験です。液晶、ボタン、電池制御は含みません。外部 5 V 電源で大人が試験してください。

## ホスト試験

[模擬電源監視と人工ログの集計手順](docs/power-timing.md) もホスト試験に含みます。電池の閾値は未校正で、実機の遮断出力はありません。

Ubuntu で cmake、g++、libturbojpeg0-dev、python3-pil を用意します。ホスト版はカラーバー専用です。

```sh
cmake -S app -B build -DPython3_EXECUTABLE=/usr/bin/python3
cmake --build build
ctest --test-dir build --output-on-failure
build/kidscam bars.jpg
```

## 自分で作ったイメージを Windows で使う

配布条件の確認が済むまで、Actions にはイメージを添付しません。下記の Linux 手順で生成・検査した後、次を実行します。

```sh
cd out/images
xz -T2 -k sdcard.img
xz -t sdcard.img.xz
sha256sum sdcard.img sdcard.img.xz > SHA256SUMS
sha256sum -c SHA256SUMS
```

`sdcard.img.xz` と同じビルドの `SHA256SUMS` を自分の Windows PC にコピーします。PowerShell で圧縮ファイルの値を照合してください。CI のハッシュはその実行の記録であり、ローカル生成物とは異なる場合があります。

```powershell
Get-FileHash .\sdcard.img.xz -Algorithm SHA256
Get-Content .\SHA256SUMS
```

一致したら Raspberry Pi Imager のカスタムイメージで `sdcard.img.xz` を選択し、OS カスタマイズを適用せず、試験専用の microSD（2 GB 以上）に書き込みます。**書き込みは既存の写真を含むカードの内容を消します。** Windows が Linux 領域のフォーマットを提案してもキャンセルしてください。

## 筐体の設計資料

[Rev M と P2.6 の発注前確認](hardware/p26/)（EXPERIMENTAL・発注保留）。以下の Rev E は履歴です。

[Rev E の組立図・STEP・印刷用 STL・検査手順](hardware/revE/README.md) を参照してください。液晶を使わず、本体を貫通するファインダーで構図を決める試作です。電源基板と単3形電池ホルダーの形状は仮です。

## PC 用セットアップ

[個体設定と QR の作成・復旧手順](docs/pc-setup.md) を参照してください。設定済みイメージと QR は非公開で管理してください。本体の設定取込みと無線サービスは未実装です。

## 実機での合格条件

1. 電源を外した状態で 3.3 V TTL の USB-UART を接続します。Pi の物理ピン 6 (GND) → GND、8 (GPIO14 TX) → アダプタ RX、10 (GPIO15 RX) → アダプタ TX。VCC は接続せず、5 V 信号や RS-232 は使いません。
2. microSD を挿し、端末を 115200 bps、8N1、フロー制御なしで開いてから Pi に給電します。ログを保存し、`KIDSCAM_BOOT_OK` を確認します。試験用 UART は root、パスワードなしです。物理アクセスを管理し、製品化前に無効にしてください。Wi-Fi と Bluetooth は overlay で無効化し、SSH は含めていません。
3. `cat /proc/mounts` で下表の状態を確認します。`KIDSCAM_MOUNT_ERROR` の場合は書き込まず、`dmesg` とマウント一覧を記録します。起動時の自動フォーマットはありません。
4. 次を実行します。再起動後にもマーカーを確認し、再ログインして `cat /photos/pr1-test.txt` が `kidscam` を返せば合格です。

```sh
echo kidscam > /photos/pr1-test.txt
sync
reboot
```

5. `poweroff` で正常終了し、停止ログを確認してから給電を外します。ソフトウェア停止だけでは電源は切れません。

| MBR | 容量 | 用途 |
|---|---:|---|
| p1 | 64 MiB | FAT、ファームウェア・Image・DTB。Linux からは自動マウントしない |
| p2 | 192 MiB | ext4、/ は ro。/run と /tmp は tmpfs |
| p3 | 1024 MiB | ext4、/photos は rw。自動拡張なし |

先頭 1 MiB を含めて 1281 MiB 固定です。写真の実効容量は ext4 の管理領域などの分だけ小さくなります。

## Linux でビルドする

x86_64 Ubuntu 24.04 用の依存パッケージは [CI](.github/workflows/image.yml) を参照してください。空の out から開始します。

```sh
git submodule update --init --recursive
make -C third_party/buildroot O="$PWD/out" BR2_EXTERNAL="$PWD/external" kidscam_defconfig
make -C out
sha256sum out/images/sdcard.img
LC_ALL=C python3 tools/check-image.py out/images/sdcard.img
```

Buildroot 2026.02.3 の `raspberrypizero2w_64_defconfig` から派生し、AArch64、Bootlin glibc、bcm2711 カーネル設定、`broadcom/bcm2710-rpi-zero-2-w` を継承します。クロック変更はありません。設定と SD レイアウトは [external](external) にあります。ビルド済みイメージの検査はマウント不要です。

CI は検査記録 inspection.txt、圧縮前後の SHA256SUMS、パッケージ情報 packages.json、Git の revisions.txt だけを 7 日間保存します。カーネルの固定コミットは packages.json の linux.downloads にあります。再配布前に `make -C out legal-info` の結果と、ファームウェア・ツールチェーンを含む各ライセンス、ソース提供義務を確認してください。

## UART から 1 枚撮る

無通電で Zero 用 CSI ケーブル（22 ピン ↔ 15 ピン）を取り付けます。自動検出は無効で imx708 overlay を明示します。eudev がモジュールを読み込みます。DW9817 は dw9807-vcm ドライバーの対象です。CMA は試験値 160 MiB です。

起動後に /photos が rw であることを確認し、UART 端末側でログを保存します。

```sh
cat /proc/mounts
dmesg | grep -Ei 'imx708|dw98|unicam|isp|cma'
kidscam /photos/near-1.jpg
sync
```

640×360 を要求して連続取得後、4608×2592 に再設定します。各段階で露光時間×アナログゲインと赤・青ゲインが最初の値から ±5% 内に 4 フレーム続くことを確認します。連続 AF の合焦も 4 フレーム待ちます。試験用の AF 期限（3 秒）を過ぎると、合焦が不安定でも警告を出して露出・色の安定した新しいフレームで進みます。各段階で 15 秒以内に有効な映像が安定しなければ失敗します。

約 20 cm と遠景を交互に各 5 枚、毎回別名で撮ります。失敗時は標準エラーと dmesg を保存し、IPA と調整データの欠落、CSI 接続、ドライバー、AF の状態を確認します。正常停止後、Linux PC で写真領域を開き、10 枚の寸法、ピント、色、向きと暗所での挙動を確認してください。

## 写真の保存と中断時の確認

名前を指定する場合は `kidscam /photos/near-1.jpg`、自動採番では `kidscam --auto /photos` を使います。ホスト版では書込み可能な一時ディレクトリを指定してください。実機では事前に /photos のマウントを確認してください。ディレクトリは自動作成しません。

自動採番は毎回 `IMG_00000001.jpg` から `IMG_99999999.jpg` の形式に一致する最大番号の次を使います。日時は不要です。各写真に Linux の getrandom で 128 ビットの ID を発行し、ファイルの拡張属性 `user.kidscam.id` に保存します。拡張属性に対応した ext4 を想定し、乱数取得や属性の保存に失敗すると確定しません。属性を保持しないコピーでは ID が失われます。破損画像の番号も保持し、上限では停止します。同じディレクトリに排他的に一時ファイルを作成し、書込み、ファイルの fsync、close、renameat2（RENAME_NOREPLACE）、親ディレクトリの fsync の順に処理します。同名競合時は自動採番だけが次の番号を試します。

| 終了コード | 状態と対応 |
|---|---|
| 0 | 両方の同期が成功しました。 |
| 1 | 新しい写真の確定前に失敗しました。原因を確認してください。既存ファイルは上書きしません。 |
| 2 | 引数が不正です。 |
| 3 | ファイル名は確定しましたが、親ディレクトリの同期に失敗しました。永続性は不明です。自動再試行せず、表示されたパスとログを確認してください。 |

強制終了後に残る `.kidscam-*.tmp` は採番から除外します。他プロセスが使用中の可能性があるため、自動削除や写真への昇格は行いません。再起動時は実際に残った確定名から再開します。ホスト試験でのプロセス中断は、実 microSD の電源断試験とは別です。実機の書込みと電源断耐性は未確認です。

## ボタンと省電力制御のホスト試験

`ctest --test-dir build -R '^controls$' --output-on-failure` で仮想時計と模擬入出力を使います。[制御ライブラリ](app/core/controls.hpp) は ARM 向けにもコンパイルします。撮影 CLI と実機のイベントループはまだ接続していません。GPIO 操作、無線起動、アンマウント、OS 停止、電源遮断は実行しません。

- 起動時に押されている電源ボタンは一度離してから有効になります。入力にはチャタリング除去済みの電源状態を渡します。2 秒以上の長押しで終了を要求します。
- 無操作 30 秒でセンサー停止を要求します。待機中の最初のシャッターには撮影 ID を 1 件発行し、復帰完了後に同じ ID で撮影を要求します。無線の準備完了は撮影の条件に含みません。閲覧操作は無操作時間だけをリセットし、定期照会は操作として数えません。
- 緑の点灯は準備完了、緑の間欠 1 回は待機、2 回は復帰中です。青 2 回は転送中、橙の点灯は保存中です。赤の点滅回数は 1 が合焦警告、2 がカメラ異常、3 が保存失敗、4 が確定後の同期失敗、5 が終了処理の失敗です。保存成功音はファイルと親ディレクトリの同期成功時だけ要求します。
- 無操作 180 秒または長押しで新規受付を止め、進行中の撮影・保存を待ちます。転送の完了を待つ猶予は暫定 5 秒です。超過時は中止完了を待ちます。続いて AP 停止、写真領域の同期、アンマウントの成功を順番に確認してから終了要求を記録します。停止済みの AP は停止成功として扱う想定です。
