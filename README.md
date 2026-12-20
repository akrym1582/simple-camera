# KidsCamera

Raspberry Pi Zero 2 W 向けの試作用 SD イメージ。計画の PR 1 では UART での起動確認と写真領域の永続化を扱います。撮影・液晶・ボタン・電池制御は未実装です。外部 5 V 電源で大人が試験してください。

## イメージを入手する

GitHub の **Actions → KidsCamera SD image** で対象コミットの成功した実行を開き、Artifacts の `kidscam-zero2w-…` をダウンロードして ZIP を展開します。保存期間は 7 日です。Windows では展開先で次を実行し、SHA256SUMS の同名ファイルの値と照合します。

```powershell
Get-FileHash .\sdcard.img.xz -Algorithm SHA256
Get-Content .\SHA256SUMS
```

一致したら Raspberry Pi Imager のカスタムイメージで `sdcard.img.xz` を選択し、OS カスタマイズを適用せず、試験専用の microSD（2 GB 以上）に書き込みます。**書き込みは既存の写真を含むカードの内容を消します。** Windows が Linux 領域のフォーマットを提案してもキャンセルしてください。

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

CI は圧縮イメージ、圧縮前後の SHA256SUMS、パッケージ情報 packages.json、Git の revisions.txt を保存します。カーネルの固定コミットは packages.json の linux.downloads にあります。再配布前に `make -C out legal-info` の結果と、ファームウェア・ツールチェーンを含む各ライセンス、ソース提供義務を確認してください。
